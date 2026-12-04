"""F5 — Tests automatizados de endpoints REST (FastAPI + TestClient + SearchLog)."""

from pathlib import Path
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

import app.main as main_mod
from app.infra.db import make_engine
from app.infra.orm import SearchLog
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.engine import SearchEngine, SongMeta
from app.retrieval.kmeans import LyricsClusterModel
from app.retrieval.tfidf import TfidfIndex


class _DummyDBEngine:
    def dispose(self) -> None:
        pass


def _build_mini_engine() -> SearchEngine:
    """Construye un SearchEngine pequeño y determinista en memoria (9 canciones, 3 géneros)."""
    raw_songs = [
        # Rock (ES)
        SongMeta(1, "De Música Ligera", "Soda Stereo", "Canción Animal", "rock", "es",
                 "http://img/1.jpg", "http://aud/1.m4a", "http://ext/1",
                 "Ella durmió al calor de las masas y yo desperté queriendo soñar de música ligera"),
        SongMeta(2, "Persiana Americana", "Soda Stereo", "Signos", "rock", "es",
                 "http://img/2.jpg", "http://aud/2.m4a", "http://ext/2",
                 "Yo te prefiero fuera de foco inalcanzable soñar despierto en la noche"),
        SongMeta(3, "En el Muelle de San Blas", "Maná", "Sueños Líquidos", "rock", "es",
                 "http://img/3.jpg", "http://aud/3.m4a", "http://ext/3",
                 "Ella despidió a su amor el partió en un barco en el muelle de San Blas soñar"),
        SongMeta(4, "Lamento Boliviano", "Los Enanitos Verdes", "Big Bang", "rock", "es",
                 "http://img/4.jpg", "http://aud/4.m4a", "http://ext/4",
                 "Me quieren agitar me incitan a gritar borracho y loco mi corazón idiota soñar"),
        # Electronic (EN)
        SongMeta(5, "Only You", "Alesso", "Forever", "electronic", "en",
                 "http://img/5.jpg", "http://aud/5.m4a", "http://ext/5",
                 "Just me and you tonight only you dancing under neon lights music"),
        SongMeta(6, "Just Bang", "The Chemical Brothers", "Born in the Echoes", "electronic", "en",
                 "http://img/6.jpg", "http://aud/6.m4a", "http://ext/6",
                 "Let us bang on the dancefloor electronic rhythm tonight lights"),
        SongMeta(7, "One More Time", "Daft Punk", "Discovery", "electronic", "en",
                 "http://img/7.jpg", "http://aud/7.m4a", "http://ext/7",
                 "One more time we are gonna celebrate music dancing tonight rhythm"),
        # HipHop (EN)
        SongMeta(8, "99 Problems", "JAY-Z", "The Black Album", "hiphop", "en",
                 "http://img/8.jpg", "http://aud/8.m4a", "http://ext/8",
                 "If you are having girl problems I feel bad for you son got 99 problems street"),
        SongMeta(9, "What Up Gangsta", "50 Cent", "Get Rich", "hiphop", "en",
                 "http://img/9.jpg", "http://aud/9.m4a", "http://ext/9",
                 "What up gangsta street problems hustle city nights rhyme"),
    ]

    pp = TextPreprocessor()
    song_ids = [s.id for s in raw_songs]
    catalog = {s.id: s for s in raw_songs}

    search_docs = [
        pp.add_bigrams(pp.song_document(s.title, s.artist, s.lyrics, s.language))
        for s in raw_songs
    ]
    rec_docs = [
        pp.lyrics_recommendation_doc(s.title, s.lyrics, s.language)
        for s in raw_songs
    ]

    search_idx = TfidfIndex.fit(search_docs, song_ids)
    rec_idx = TfidfIndex.fit(rec_docs, song_ids)
    clusters = LyricsClusterModel.fit(rec_idx.matrix, song_ids, n_clusters=3, seed=42)

    return SearchEngine(search_idx, rec_idx, clusters, catalog, pp)


@pytest.fixture()
def api_ctx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Levanta TestClient con lifespan real pero usando mini_engine y espía de SearchLog."""
    fake_npz = tmp_path / "search_tfidf"
    fake_npz.mkdir(parents=True, exist_ok=True)
    (fake_npz / "tfidf.npz").write_bytes(b"stub")

    mini_engine = _build_mini_engine()
    logged_entries: list[dict] = []

    def _fake_log_search(db_engine, query, origin, latency_ms, top_ids, transcription=None):
        logged_entries.append({
            "query": query,
            "origin": origin,
            "latency_ms": latency_ms,
            "top_ids": top_ids,
            "transcription": transcription,
        })

    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(main_mod, "make_engine", lambda: _DummyDBEngine())
    monkeypatch.setattr(main_mod.SearchEngine, "load_from_dir", lambda _dir, _db: mini_engine)
    monkeypatch.setattr(main_mod, "_log_search_safe", _fake_log_search)

    with TestClient(main_mod.app) as client:
        yield client, logged_entries


def test_health_endpoint(api_ctx):
    client, _ = api_ctx
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["n_songs"] == 9
    assert body["n_clusters"] == 3
    assert body["search_terms"] > 0
    assert body["rec_terms"] > 0


def test_genres_endpoint(api_ctx):
    client, _ = api_ctx
    resp = client.get("/genres")
    assert resp.status_code == 200
    genres = {item["genre"]: item["count"] for item in resp.json()["genres"]}
    assert genres == {"electronic": 3, "hiphop": 2, "rock": 4}


def test_search_returns_ranked_results_and_valid_recommendations(api_ctx):
    client, logged = api_ctx
    resp = client.get("/search", params={"q": "musica ligera", "top_k": 5})
    assert resp.status_code == 200

    data = resp.json()
    assert data["query"] == "musica ligera"
    assert data["total"] >= 1
    assert len(data["results"]) == data["total"]

    top_hit = data["results"][0]
    assert top_hit["id"] == 1
    assert top_hit["title"] == "De Música Ligera"
    assert top_hit["score"] > 0.0
    assert top_hit["snippet"] != ""

    returned_ids = {item["id"] for item in data["results"]}
    rec_ids = {r["id"] for r in top_hit["recommendations"]}
    assert len(top_hit["recommendations"]) <= 3
    assert returned_ids.isdisjoint(rec_ids)

    assert len(logged) == 1
    assert logged[0]["query"] == "musica ligera"
    assert logged[0]["origin"] == "text"
    assert logged[0]["top_ids"][0] == 1


def test_search_genre_filter_and_case_insensitivity(api_ctx):
    client, _ = api_ctx
    resp = client.get("/search", params={"q": "tonight music", "genre": "ELECTRONIC"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["genre"] == "electronic"
    assert body["total"] >= 1
    assert all(item["genre"] == "electronic" for item in body["results"])


def test_search_no_match_and_blank_query_return_empty_without_zero_scores(api_ctx):
    client, _ = api_ctx

    r_unknown = client.get("/search", params={"q": "123999inexistente"})
    assert r_unknown.status_code == 200
    assert r_unknown.json()["total"] == 0
    assert r_unknown.json()["results"] == []

    r_blank = client.get("/search", params={"q": "   "})
    assert r_blank.status_code == 200
    assert r_blank.json()["total"] == 0
    assert r_blank.json()["terms"] == []


def test_search_validation_errors_and_origin_fallback(api_ctx):
    client, logged = api_ctx

    assert client.get("/search").status_code == 422
    bad_genre = client.get("/search", params={"q": "rock", "genre": "salsa"})
    assert bad_genre.status_code == 422
    assert client.get("/search", params={"q": "rock", "top_k": 0}).status_code == 422
    assert client.get("/search", params={"q": "rock", "top_k": 51}).status_code == 422

    client.get("/search", params={"q": "99", "origin": "voice"})
    client.get("/search", params={"q": "99", "origin": "desconocido"})
    assert logged[-2]["origin"] == "voice"
    assert logged[-1]["origin"] == "text"


def test_song_detail_found_and_404(api_ctx):
    client, _ = api_ctx

    ok = client.get("/songs/1")
    assert ok.status_code == 200
    detail = ok.json()
    assert detail["id"] == 1
    assert "música ligera" in detail["lyrics"].lower()
    assert all(r["id"] != 1 for r in detail["recommendations"])

    missing = client.get("/songs/999999")
    assert missing.status_code == 404


def test_cors_preflight_headers(api_ctx):
    client, _ = api_ctx
    resp = client.options(
        "/search",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert "access-control-allow-origin" in resp.headers


def test_log_search_persists_in_postgres():
    """Integración real con PostgreSQL: verifica escritura en search_log y limpia su fila."""
    db_engine = make_engine()
    try:
        with db_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        db_engine.dispose()
        pytest.skip(f"PostgreSQL no disponible en este entorno: {exc}")

    marker_query = f"__pytest_f5_{uuid.uuid4().hex[:10]}__"
    try:
        main_mod._log_search_safe(
            db_engine=db_engine,
            query=f"  {marker_query}  ",
            origin="voice",
            latency_ms=12.34,
            top_ids=[2014, 1670],
        )

        with Session(db_engine) as session:
            row = session.scalar(
                select(SearchLog).where(SearchLog.query == f"  {marker_query}  ")
            )
            assert row is not None
            assert row.query_clean == marker_query.replace("_", " ").strip()
            assert row.model == "tfidf_dual+kmeans_k9"
            assert row.origin == "voice"
            assert row.latency_ms == pytest.approx(12.34)
            assert row.top_ids == [2014, 1670]
    finally:
        with Session(db_engine) as session:
            session.execute(
                delete(SearchLog).where(SearchLog.query == f"  {marker_query}  ")
            )
            session.commit()
        db_engine.dispose()