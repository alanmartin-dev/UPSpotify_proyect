"""F7 — Evaluación de voz: preview de iTunes → transcripción → ¿la canción correcta está en el top?"""

from app.benchmarks.pipeline import build_search_service
from app.benchmarks.voice import evaluate_clips, sample_by_genre, summarize_voice
from app.domain.models import Transcription
from app.nlp.preprocess import TextPreprocessor
from tests.test_api import SONGS


class ScriptedTranscriber:
    """Devuelve el texto preparado para cada audio (el audio aquí es el id de la canción en bytes)."""

    model_name = "scripted"

    def __init__(self, by_audio):
        self.by_audio = by_audio

    def transcribe(self, audio: bytes) -> Transcription:
        text, lang = self.by_audio[audio]
        return Transcription(text=text, language=lang, duration_s=30.0)


def test_sample_is_balanced_by_genre_reproducible_and_only_with_preview():
    rows = [{"id": i, "genre": g, "preview_url": None if i % 7 == 0 else f"u{i}"}
            for i, g in enumerate(["rock", "hiphop", "electronic"] * 20, 1)]
    a, b = sample_by_genre(rows, per_genre=5, seed=42), sample_by_genre(rows, per_genre=5, seed=42)
    assert a == b and len(a) == 15
    assert sorted(r["genre"] for r in a) == sorted(["rock", "hiphop", "electronic"] * 5)
    assert all(r["preview_url"] for r in a)
    assert sample_by_genre(rows, per_genre=5, seed=7) != a


def test_evaluate_ranks_the_target_song_with_the_transcribed_text():
    service = build_search_service(SONGS, TextPreprocessor())
    rock0, electro2 = SONGS[0], SONGS[14]  # "corazón roto de amor en la ciudad" · "feel the bass in the night"
    clips = [{"id": rock0.id, "language": "es", "genre": "rock"},
             {"id": electro2.id, "language": "en", "genre": "electronic"},
             {"id": 99, "language": "es", "genre": "rock"}]
    stt = ScriptedTranscriber({b"%d" % rock0.id: ("corazón roto de amor en la ciudad", "es"),
                               b"%d" % electro2.id: ("feel the bass", "es"),
                               b"99": ("", None)})
    cases = evaluate_clips(service, clips, stt, audio_of=lambda c: b"%d" % c["id"])
    assert [c["rank"] for c in cases[:1]] == [1]
    assert cases[1]["rank"] is not None and cases[1]["language_ok"] is False
    assert cases[2]["rank"] is None and cases[2]["empty"] is True
    assert all(c["transcribe_ms"] >= 0 for c in cases)


def test_summary_reports_recall_language_accuracy_and_empty_rate():
    cases = [{"rank": 1, "language_ok": True, "empty": False, "transcribe_ms": 100.0, "words": 20},
             {"rank": 7, "language_ok": True, "empty": False, "transcribe_ms": 300.0, "words": 10},
             {"rank": None, "language_ok": False, "empty": True, "transcribe_ms": 200.0, "words": 0},
             {"rank": 40, "language_ok": False, "empty": False, "transcribe_ms": 200.0, "words": 5}]
    s = summarize_voice(cases)
    assert (s["n"], s["recall@1"], s["recall@10"], s["no_encontrada"]) == (4, 0.25, 0.5, 0.25)
    assert s["idioma_ok"] == 0.5 and s["vacias"] == 0.25
    assert s["transcribe_ms_media"] == 200.0 and round(s["transcribe_ms_desv"], 1) == 81.6
