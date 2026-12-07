"""F7 — POST /api/search/audio (contract-proposal.md §3): audio → transcripción → la misma búsqueda de la F6.

El transcriptor es falso (no carga Whisper); el servicio de búsqueda es el pipeline real en memoria.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.main import MAX_AUDIO_BYTES, create_app
from app.benchmarks.pipeline import build_search_service
from app.domain.models import NO_MATCH_MESSAGE, Transcription
from app.nlp.preprocess import TextPreprocessor
from tests.test_api import SONGS, FakeSearchLog, _check_contract

AUDIO = b"RIFF....WAVEfmt fake audio bytes"


class FakeTranscriber:
    model_name = "whisper-fake"

    def __init__(self, text="amor en la ciudad", language="es", fail=False):
        self.text, self.language, self.fail, self.calls = text, language, fail, []

    def transcribe(self, audio: bytes) -> Transcription:
        self.calls.append(audio)
        if self.fail:
            raise ValueError("formato de audio no reconocido")
        return Transcription(text=self.text, language=self.language, duration_s=4.2)


def _client(transcriber, log=None):
    service = build_search_service(SONGS, TextPreprocessor())
    return TestClient(create_app(service, log or FakeSearchLog(), cors_origins=["http://localhost:5173"],
                                 transcriber=transcriber))


def _post(client, audio=AUDIO, **form):
    return client.post("/api/search/audio", files={"file": ("fragmento.webm", audio, "audio/webm")}, data=form)


def test_audio_search_transcribes_and_answers_with_the_search_contract():
    stt = FakeTranscriber()
    res = _post(_client(stt))
    assert res.status_code == 200
    body = res.json()
    assert body["transcription"] == "amor en la ciudad" and body["query"] == "amor en la ciudad"
    _check_contract({k: v for k, v in body.items() if k != "transcription"})
    assert body["results"]
    assert body["meta"]["language"] == "es" and body["meta"]["transcriber"] == "whisper-fake"
    assert body["meta"]["transcribeMs"] >= 0
    assert stt.calls == [AUDIO]


def test_audio_search_gives_the_same_results_as_typing_the_transcription():
    client = _client(FakeTranscriber())
    spoken = _post(client).json()
    typed = client.get("/api/search", params={"q": "amor en la ciudad"}).json()
    assert spoken["results"] == typed["results"] and spoken["related"] == typed["related"]


def test_audio_search_respects_top_k_related_k_and_genre():
    body = _post(_client(FakeTranscriber("noche amor")), topK="4", relatedK="1", genre="hiphop").json()
    _check_contract({k: v for k, v in body.items() if k != "transcription"}, top_k=4, related_k=1)
    assert body["results"] and all(r["track"]["genres"] == ["hiphop"] for r in body["results"])


def test_audio_search_is_logged_as_voice_with_its_transcription():
    log = FakeSearchLog()
    body = _post(_client(FakeTranscriber(), log)).json()
    (entry,) = log.entries
    assert entry.origin == "voice" and entry.transcription == "amor en la ciudad"
    assert entry.query == "amor en la ciudad" and entry.top_ids == [int(r["track"]["id"]) for r in body["results"]]


def test_text_search_is_logged_without_transcription():
    log = FakeSearchLog()
    _client(FakeTranscriber(), log).get("/api/search", params={"q": "amor"})
    assert log.entries[0].origin == "text" and log.entries[0].transcription is None


def test_nothing_understood_is_an_empty_answer_not_an_error():
    log = FakeSearchLog()
    res = _post(_client(FakeTranscriber(text="", language=None), log))
    assert res.status_code == 200
    body = res.json()
    assert body["transcription"] == "" and body["results"] == [] and body["related"] == {}
    assert body["meta"]["noMatch"] is True and body["meta"]["message"] == NO_MATCH_MESSAGE
    assert log.entries[0].origin == "voice" and log.entries[0].top_ids == []


def test_empty_file_is_a_400():
    stt = FakeTranscriber()
    res = _post(_client(stt), audio=b"")
    assert res.status_code == 400 and stt.calls == []


def test_too_large_file_is_a_413():
    stt = FakeTranscriber()
    res = _post(_client(stt), audio=b"0" * (MAX_AUDIO_BYTES + 1))
    assert res.status_code == 413 and stt.calls == []


def test_unreadable_audio_is_a_422():
    assert _post(_client(FakeTranscriber(fail=True))).status_code == 422


def test_unknown_genre_is_a_422():
    assert _post(_client(FakeTranscriber()), genre="pop").status_code == 422


@pytest.mark.parametrize("form", [{"topK": "0"}, {"topK": "51"}, {"relatedK": "11"}])
def test_invalid_form_fields_are_rejected(form):
    assert _post(_client(FakeTranscriber()), **form).status_code == 422


def test_missing_file_is_a_422():
    assert _client(FakeTranscriber()).post("/api/search/audio", data={"topK": "3"}).status_code == 422


def test_without_transcriber_the_route_answers_503_and_text_search_still_works():
    client = _client(None)
    assert _post(client).status_code == 503
    assert client.get("/api/search", params={"q": "amor"}).status_code == 200


def test_health_reports_the_voice_model():
    assert _client(FakeTranscriber()).get("/api/health").json()["voice"] == "whisper-fake"
    assert _client(None).get("/api/health").json()["voice"] is None


def test_transcriber_config_comes_from_the_environment():
    from app.api.main import load_transcriber

    made = []
    factory = lambda model, vad_filter, languages, beam_size: made.append((model, vad_filter, languages, beam_size)) or "stt"  # noqa: E731
    assert load_transcriber({}, factory) == "stt" and made[-1] == ("small", False, ("es", "en"), 5)
    assert load_transcriber({"WHISPER_MODEL": "base", "WHISPER_VAD": "1", "WHISPER_BEAM": "1"}, factory) == "stt"
    assert made[-1] == ("base", True, ("es", "en"), 1)
    assert load_transcriber({"WHISPER_MODEL": "off"}, factory) is None and len(made) == 2


def test_a_transcriber_that_cannot_load_leaves_voice_off():
    from app.api.main import load_transcriber

    def broken(*a, **k):
        raise RuntimeError("sin red para descargar el modelo")

    assert load_transcriber({}, broken) is None


def test_audio_search_can_use_the_embedding_model():
    from tests.test_embeddings import _service

    service = build_search_service(SONGS, TextPreprocessor())
    client = TestClient(create_app(service, FakeSearchLog(), cors_origins=[], transcriber=FakeTranscriber(),
                                   embed_service=_service()[0]))
    body = _post(client, model="embed").json()
    assert body["meta"]["model"].startswith("embed-cosine") and body["transcription"] == "amor en la ciudad"



@pytest.mark.parametrize("raw, expected", [("", 5), ("1", 1), ("3", 3), ("0", 1), ("99", 10), ("x", 5)])
def test_beam_size_from_env(raw, expected):
    from app.api.main import beam_size_from_env
    assert beam_size_from_env({"WHISPER_BEAM": raw}) == expected
