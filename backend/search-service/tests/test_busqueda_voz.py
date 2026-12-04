"""Tests autocontenidos para el endpoint POST /search/voice."""

import io
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

import app.main as main_mod
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.engine import SearchEngine, SongMeta
from app.retrieval.kmeans import LyricsClusterModel
from app.retrieval.tfidf import TfidfIndex


class _DummyDBEngine:
    def dispose(self) -> None:
        pass


class _DummyTranscriber:
    def __init__(self, text: str = "musica ligera", language: str = "es", duration_sec: float = 2.5):
        self._text = text
        self._language = language
        self._duration_sec = duration_sec

    def transcribe_bytes(self, audio_bytes: bytes, suffix: str = ".wav") -> dict:
        return {
            "transcription": self._text,
            "language": self._language,
            "duration_sec": self._duration_sec,
        }


def _build_voice_engine() -> SearchEngine:
    songs = [
        SongMeta(
            1,
            "De Música Ligera",
            "Soda Stereo",
            "Canción Animal",
            "rock",
            "es",
            "http://img/1.jpg",
            "http://aud/1.m4a",
            "http://ext/1",
            "Ella durmió al calor de las masas y yo desperté queriendo soñar de música ligera",
        ),
        SongMeta(
            2,
            "One More Time",
            "Daft Punk",
            "Discovery",
            "electronic",
            "en",
            "http://img/2.jpg",
            "http://aud/2.m4a",
            "http://ext/2",
            "One more time we are gonna celebrate music dancing tonight rhythm",
        ),
    ]
    pp = TextPreprocessor()
    ids = [s.id for s in songs]
    catalog = {s.id: s for s in songs}
    search_docs = [pp.add_bigrams(pp.song_document(s.title, s.artist, s.lyrics, s.language)) for s in songs]
    rec_docs = [pp.lyrics_recommendation_doc(s.title, s.lyrics, s.language) for s in songs]
    search_idx = TfidfIndex.fit(search_docs, ids)
    rec_idx = TfidfIndex.fit(rec_docs, ids)
    clusters = LyricsClusterModel.fit(rec_idx.matrix, ids, n_clusters=2, seed=42)
    return SearchEngine(search_idx, rec_idx, clusters, catalog, pp)


@pytest.fixture()
def voice_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake_npz = tmp_path / "search_tfidf"
    fake_npz.mkdir(parents=True, exist_ok=True)
    (fake_npz / "tfidf.npz").write_bytes(b"stub")

    engine = _build_voice_engine()
    logged: list[dict] = []

    def _fake_log(db_engine, query, origin, latency_ms, top_ids, transcription=None):
        logged.append({
            "query": query,
            "origin": origin,
            "latency_ms": latency_ms,
            "top_ids": top_ids,
            "transcription": transcription,
        })

    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(main_mod, "make_engine", lambda: _DummyDBEngine())
    monkeypatch.setattr(main_mod, "SpeechTranscriber", lambda **_kwargs: _DummyTranscriber())
    monkeypatch.setattr(main_mod.SearchEngine, "load_from_dir", lambda _dir, _db: engine)
    monkeypatch.setattr(main_mod, "_log_search_safe", _fake_log)

    with TestClient(main_mod.app) as client:
        client.app.state.transcriber = _DummyTranscriber()
        yield client, logged


def test_voice_search_success_and_logs_voice_origin(voice_client):
    client, logged = voice_client
    client.app.state.transcriber = _DummyTranscriber(
        text="musica ligera",
        language="es",
        duration_sec=3.2,
    )

    resp = client.post(
        "/search/voice",
        files={"file": ("clip.wav", io.BytesIO(b"RIFF....WAVEfmt "), "audio/wav")},
        data={"top_k": "3"},
    )
    assert resp.status_code == 200

    body = resp.json()
    assert body["transcription"] == "musica ligera"
    assert body["detected_language"] == "es"
    assert body["audio_duration_sec"] == pytest.approx(3.2)
    assert body["total"] >= 1
    assert body["results"][0]["id"] == 1

    assert len(logged) == 1
    assert logged[0]["origin"] == "voice"
    assert logged[0]["transcription"] == "musica ligera"
    assert logged[0]["query"] == "musica ligera"


def test_voice_search_empty_file_returns_400(voice_client):
    client, _ = voice_client
    resp = client.post(
        "/search/voice",
        files={"file": ("empty.wav", io.BytesIO(b""), "audio/wav")},
    )
    assert resp.status_code == 400
