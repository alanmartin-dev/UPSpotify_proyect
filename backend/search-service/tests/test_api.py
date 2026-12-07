"""F6 — API HTTP: contrato del front (docs/api-contract.md + src/services/types.ts + contract-proposal.md).

El servicio es el pipeline real (TF-IDF, título, recomendador) sobre un corpus en memoria: se prueba
el contrato con el modelo de verdad, sin Postgres.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.benchmarks.pipeline import build_search_service
from app.domain.models import NO_MATCH_MESSAGE, SongRecord
from app.nlp.preprocess import TextPreprocessor

LYRICS = {
    "rock": ["corazón roto de amor en la ciudad", "guitarra y noche en la carretera", "amor eterno bajo la lluvia",
             "la ciudad duerme y yo no", "rock and roll toda la noche", "corazón de piedra y fuego"],
    "hiphop": ["las calles del barrio hablan de amor", "rimas en la noche de la ciudad", "dinero y poder en el barrio",
               "flow en la esquina toda la noche", "mi barrio mi gente mi amor", "beats y rimas hasta el amanecer"],
    "electronic": ["dance all night in the city lights", "love is the drug tonight", "feel the bass in the night",
                   "city lights and electric love", "we dance until the morning", "night drive electric dreams"],
}
SONGS = [
    SongRecord(id=gi * 10 + i, title=f"Canción {genre} {i}", artist=f"Artista {genre} {i % 3}",
               album=None if i == 0 else f"Álbum {i}", genre=genre, year=None if i == 1 else 2000 + i,
               duration_ms=200000 + i, cover_url=None if i == 2 else f"https://img/{gi}{i}.jpg",
               preview_url=None if i == 3 else f"https://audio/{gi}{i}.m4a",
               external_url=f"https://itunes/{gi}{i}", lyrics=f"{lyric}\nsegunda línea {i}\ntercera línea",
               language="en" if genre == "electronic" else "es")
    for gi, (genre, lyrics) in enumerate(LYRICS.items()) for i, lyric in enumerate(lyrics)
]
BY_ID = {s.id: s for s in SONGS}

TRACK_KEYS = {"id", "title", "artist", "album", "coverUrl", "previewUrl", "durationMs", "genres", "year", "externalUrl"}
TRACK_REQUIRED = {"id", "title", "artist", "previewUrl", "durationMs", "genres"}


class FakeSearchLog:
    def __init__(self, fail=False):
        self.entries, self.fail = [], fail

    def record(self, entry):
        if self.fail:
            raise RuntimeError("la base no responde")
        self.entries.append(entry)


@pytest.fixture()
def log():
    return FakeSearchLog()


@pytest.fixture()
def client(log):
    service = build_search_service(SONGS, TextPreprocessor())
    return TestClient(create_app(service, log, cors_origins=["http://localhost:5173"]))


def _check_track(track):
    assert TRACK_REQUIRED <= set(track) <= TRACK_KEYS
    assert isinstance(track["id"], str) and isinstance(track["genres"], list)
    assert isinstance(track["durationMs"], int)
    assert track["previewUrl"] is None or isinstance(track["previewUrl"], str)
    assert all(v is not None for k, v in track.items() if k != "previewUrl")  # opcionales: ausentes, no null


def _check_contract(body, top_k=10, related_k=3):
    assert set(body) == {"query", "results", "related", "meta"}
    assert {"model", "tookMs", "candidates"} <= set(body["meta"])
    scores = [r["score"] for r in body["results"]]
    assert len(scores) <= top_k and scores == sorted(scores, reverse=True) and all(0 < s <= 1 for s in scores)
    ids = [r["track"]["id"] for r in body["results"]]
    assert set(body["related"]) == set(ids)
    flat = [x["track"]["id"] for group in body["related"].values() for x in group]
    assert not set(flat) & set(ids) and len(flat) == len(set(flat))
    for r in body["results"]:
        _check_track(r["track"])
        assert isinstance(r["snippet"], str) and r["snippet"]
    for group in body["related"].values():
        assert len(group) <= related_k
        rel_scores = [x["score"] for x in group]
        assert rel_scores == sorted(rel_scores, reverse=True) and all(0 < s <= 1 for s in rel_scores)
        for x in group:
            _check_track(x["track"])


def test_get_search_follows_the_front_contract(client):
    res = client.get("/api/search", params={"q": "amor en la ciudad", "topK": 10, "relatedK": 3})
    assert res.status_code == 200
    body = res.json()
    _check_contract(body)
    assert body["query"] == "amor en la ciudad" and body["results"]
    assert body["meta"]["candidates"] == len(SONGS) and body["meta"]["model"].startswith("tfidf-cosine")
    assert "noMatch" not in body["meta"]


def test_track_fields_are_mapped_from_the_song_and_missing_optionals_are_omitted(client):
    body = client.get("/api/search", params={"q": "Canción rock 0"}).json()
    first = body["results"][0]["track"]
    song = BY_ID[int(first["id"])]
    assert (first["title"], first["artist"], first["genres"], first["durationMs"]) == (
        song.title, song.artist, [song.genre], song.duration_ms)
    tracks = [r["track"] for r in body["results"]] + [x["track"] for g in body["related"].values() for x in g]
    for t in tracks:
        s = BY_ID[int(t["id"])]
        assert ("album" in t) == (s.album is not None) and ("year" in t) == (s.year is not None)
        assert ("coverUrl" in t) == (s.cover_url is not None)
        assert t["previewUrl"] == s.preview_url  # siempre presente, null si no hay audio


def test_post_search_is_equivalent_to_get(client):
    got = client.get("/api/search", params={"q": "noche", "topK": 5, "relatedK": 2}).json()
    posted = client.post("/api/search", json={"query": "noche", "topK": 5, "relatedK": 2}).json()
    strip = lambda b: {**b, "meta": {k: v for k, v in b["meta"].items() if k != "tookMs"}}
    assert strip(got) == strip(posted)


def test_top_k_and_related_k_are_respected(client):
    body = client.get("/api/search", params={"q": "noche", "topK": 4, "relatedK": 1}).json()
    _check_contract(body, top_k=4, related_k=1)
    assert len(body["results"]) == 4
    assert all(len(g) == 1 for g in body["related"].values())


def test_defaults_are_ten_results_and_three_related(client):
    body = client.get("/api/search", params={"q": "noche amor ciudad barrio love night"}).json()
    assert len(body["results"]) == 10
    groups = [body["related"][r["track"]["id"]] for r in body["results"]]
    # 18 canciones: con 10 en el top quedan 8 para recomendar sin repetir → el 1.º grupo completo, ninguno > 3
    assert len(groups[0]) == 3 and all(len(g) <= 3 for g in groups)


def test_no_related_song_gives_an_empty_answer_with_the_message(client):
    body = client.get("/api/search", params={"q": "xyzqerty"}).json()
    assert body["results"] == [] and body["related"] == {}
    assert body["meta"]["noMatch"] is True and body["meta"]["message"] == NO_MATCH_MESSAGE


def test_genre_filter_keeps_only_that_genre(client):
    body = client.get("/api/search", params={"q": "noche amor", "genre": "hiphop"}).json()
    assert body["results"] and all(r["track"]["genres"] == ["hiphop"] for r in body["results"])


def test_genre_all_is_the_same_as_no_genre(client):
    plain = client.get("/api/search", params={"q": "noche amor"}).json()
    every = client.get("/api/search", params={"q": "noche amor", "genre": "all"}).json()
    assert every["results"] == plain["results"] and every["related"] == plain["related"]
    posted = client.post("/api/search", json={"query": "noche amor", "genre": "all"}).json()
    assert posted["results"] == plain["results"]


def test_unknown_genre_is_a_422_with_the_valid_genres(client):
    res = client.get("/api/search", params={"q": "noche", "genre": "pop"})
    assert res.status_code == 422 and "electronic, hiphop, rock" in res.json()["detail"]


@pytest.mark.parametrize("params", [{}, {"q": "x", "topK": 0}, {"q": "x", "topK": 51}, {"q": "x", "relatedK": -1},
                                    {"q": "x" * 501}])
def test_invalid_parameters_are_rejected(client, params):
    assert client.get("/api/search", params=params).status_code == 422


def test_every_search_is_logged(client, log):
    body = client.get("/api/search", params={"q": "amor en la ciudad"}).json()
    (entry,) = log.entries
    assert entry.query == "amor en la ciudad" and entry.origin == "text"
    assert entry.top_ids == [int(r["track"]["id"]) for r in body["results"]]
    assert entry.model == body["meta"]["model"] and entry.latency_ms >= 0
    assert "es:amor" in entry.terms


def test_a_failing_log_never_breaks_the_search():
    service = build_search_service(SONGS, TextPreprocessor())
    client = TestClient(create_app(service, FakeSearchLog(fail=True), cors_origins=["http://localhost:5173"]))
    assert client.get("/api/search", params={"q": "amor"}).status_code == 200


def test_cors_allows_the_front_origin_only(client):
    pre = client.options("/api/search", headers={"Origin": "http://localhost:5173",
                                                 "Access-Control-Request-Method": "POST",
                                                 "Access-Control-Request-Headers": "content-type"})
    assert pre.status_code == 200
    assert pre.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get("/api/search", params={"q": "amor"}, headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_health_reports_the_loaded_model(client):
    body = client.get("/api/health").json()
    assert body == {"status": "ok", "songs": len(SONGS), "model": body["model"],
                    "genres": ["electronic", "hiphop", "rock"], "voice": None,  # sin transcriptor (F7)
                    "models": ["tfidf"]}  # sin embeddings (F8)
    assert body["model"].startswith("tfidf-cosine")


def test_catalog_returns_real_tracks_from_the_loaded_song_repository(client):
    response = client.get("/api/catalog", params={"limit": 4})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == len(SONGS)
    assert len(body["tracks"]) == 4
    for track in body["tracks"]:
        _check_track(track)
        song = BY_ID[int(track["id"])]
        assert track["title"] == song.title
        assert track["artist"] == song.artist


def test_catalog_rejects_invalid_limits(client):
    assert client.get("/api/catalog", params={"limit": 0}).status_code == 422
    assert client.get("/api/catalog", params={"limit": 51}).status_code == 422



@pytest.mark.parametrize("raw, expected", [("", 0.12), ("0.2", 0.2), ("0", 0.0), ("abc", 0.12), ("5", 1.0), ("-1", 0.0)])
def test_min_score_from_env(raw, expected):
    from app.api.main import min_score_from_env
    assert min_score_from_env({"SEARCH_MIN_SCORE": raw}) == expected


def test_contract_marks_weak_matches():
    from app.api.contract import search_response
    from app.domain.models import WEAK_MATCH_MESSAGE, SearchResult
    meta = search_response(SearchResult(query="q", terms=[], results=[], model="m", took_ms=1, candidates=1,
                                        weak_match=True))["meta"]
    assert meta["weakMatch"] is True and meta["message"] == WEAK_MATCH_MESSAGE and "noMatch" not in meta
