"""F8 — Búsqueda y recomendación con embeddings de un LLM (Qwen3-Embedding), el mismo proceso del literal 2.

Embedder falso y determinista (hashing de palabras → vector unitario): textos que comparten palabras quedan
cerca, sin cargar ningún modelo. El modelo real se prueba con `pytest -m embed`.
"""

import zlib

import numpy as np
import pytest

from app.domain.models import Query
from app.embeddings.index import EmbeddingIndex, EmbeddingRetriever, chunks_of, embedding_text
from app.infra.repositories import InMemorySongRepository
from app.nlp.preprocess import TextPreprocessor, normalize
from app.retrieval.recommender import TfidfRecommender
from app.retrieval.snippet import SnippetExtractor
from app.services.search_service import SearchService
from tests.test_api import SONGS

DIM = 64


class HashEmbedder:
    """Bolsa de palabras con hashing: coseno alto si comparten palabras."""

    model_name = "hash-64"

    def __init__(self):
        self.queries = []

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(DIM, dtype=np.float32)
        for w in normalize(text).split():
            v[zlib.crc32(w.encode()) % DIM] += 1.0
        n = np.linalg.norm(v)
        return v / n if n else v

    def encode_documents(self, texts: list[str], batch_size: int = 4) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts])

    def encode_query(self, text: str) -> np.ndarray:
        self.queries.append(text)
        return self._vec(text)


def _service(min_score=0.0, recommender=True):
    emb = HashEmbedder()
    ids = [s.id for s in SONGS]
    index = EmbeddingIndex(emb.encode_documents([embedding_text(s) for s in SONGS]), ids, emb.model_name)
    repo = InMemorySongRepository(SONGS)
    pp = TextPreprocessor()
    rec = TfidfRecommender(index, genres=repo.genres()) if recommender else None
    return SearchService(EmbeddingRetriever(index, emb, min_score=min_score), pp, repo, SnippetExtractor(pp),
                         model_name=f"embed-cosine · {emb.model_name}", recommender=rec), emb


def test_document_text_is_title_artist_and_lyrics():
    s = SONGS[0]
    text = embedding_text(s)
    assert text.startswith(f"{s.title}\n{s.artist}\n") and text.endswith(s.lyrics)


def test_index_rows_are_unit_vectors_aligned_with_song_ids():
    emb = HashEmbedder()
    raw = emb.encode_documents([embedding_text(s) for s in SONGS]) * 3.0  # sin normalizar a propósito
    index = EmbeddingIndex(raw, [s.id for s in SONGS], emb.model_name)
    assert np.allclose(np.linalg.norm(index.matrix, axis=1), 1.0)
    assert index.song_ids == [s.id for s in SONGS] and index.dim == DIM
    with pytest.raises(ValueError):
        EmbeddingIndex(raw[:-1], [s.id for s in SONGS], emb.model_name)


def test_lyrics_are_cut_into_stanzas_of_at_most_8_lines():
    lyrics = "a\nb\n\n  \n" + "\n".join(f"l{i}" for i in range(11)) + "\n\n\nfin  \n"
    assert chunks_of(lyrics) == ["a\nb", "\n".join(f"l{i}" for i in range(8)), "l8\nl9\nl10", "fin"]
    assert chunks_of("") == [] and chunks_of(" \n\n ") == []


def _index_with_stanzas(emb):
    """Canción + sus estrofas: el verso de una letra larga queda diluido en el vector de la canción entera."""
    ids = [s.id for s in SONGS]
    chunk_ids, chunk_texts = zip(*[(s.id, c) for s in SONGS for c in chunks_of(s.lyrics)])
    return EmbeddingIndex(emb.encode_documents([embedding_text(s) for s in SONGS]), ids, emb.model_name,
                          chunks=emb.encode_documents(list(chunk_texts)), chunk_song_ids=list(chunk_ids))


def test_retriever_score_is_the_best_of_the_song_and_its_stanzas():
    """Experimento embed-fragmentos: máx(canción, estrofas) lleva el verso al top 1 (R@1 0.26 → 0.64)."""
    emb = HashEmbedder()
    index = _index_with_stanzas(emb)
    q = "segunda línea 1"
    scores = EmbeddingRetriever(index, emb).scores(Query(text=q, terms=[], full_terms=[]))
    qv = emb._vec(q)
    for row, song in enumerate(SONGS):
        best_stanza = max(float(emb._vec(c) @ qv) for c in chunks_of(song.lyrics))
        assert np.isclose(scores[row], np.clip(max(float(index.matrix[row] @ qv), best_stanza), 0, 1))
    without = EmbeddingRetriever(EmbeddingIndex(index.matrix, index.song_ids, emb.model_name), emb)
    assert np.all(scores >= without.scores(Query(text=q, terms=[], full_terms=[])) - 1e-6)


def test_songs_without_stanzas_keep_their_song_score_and_bad_stanza_owners_fail():
    emb = HashEmbedder()
    ids = [s.id for s in SONGS]
    only_first = EmbeddingIndex(emb.encode_documents([embedding_text(s) for s in SONGS]), ids, emb.model_name,
                                chunks=emb.encode_documents(["x"]), chunk_song_ids=[ids[0]])
    q = Query(text="amor", terms=[], full_terms=[])
    plain = EmbeddingRetriever(EmbeddingIndex(only_first.matrix, ids, emb.model_name), emb).scores(q)
    assert np.allclose(EmbeddingRetriever(only_first, emb).scores(q)[1:], plain[1:])
    with pytest.raises(ValueError):
        EmbeddingIndex(only_first.matrix, ids, emb.model_name, chunks=emb.encode_documents(["x"]), chunk_song_ids=[-1])


def test_retriever_scores_are_the_cosine_with_the_query_vector():
    service, emb = _service()
    q = service.build_query("corazón roto de amor en la ciudad")
    scores = service.retriever.scores(q)
    expected = np.clip(service.retriever.index.matrix @ emb._vec("corazón roto de amor en la ciudad"), 0, 1)
    assert np.allclose(scores, expected) and emb.queries == ["corazón roto de amor en la ciudad"]


def test_search_with_embeddings_keeps_the_literal_2_rules():
    """Mismo proceso que F4/F5: ≤ 10 por coseno ↓, fragmento, 3 recomendaciones fuera del top y sin repetir."""
    service, _ = _service()
    result = service.search("corazón roto de amor en la ciudad", k=10)
    scores = [r.score for r in result.results]
    assert 0 < len(scores) <= 10 and scores == sorted(scores, reverse=True) and all(0 < s <= 1 for s in scores)
    assert result.results[0].song.id == SONGS[0].id
    assert all(r.snippet for r in result.results)
    top = {r.song.id for r in result.results}
    flat = [rel.song.id for r in result.results for rel in result.related.get(r.song.id, [])]
    assert not set(flat) & top and len(flat) == len(set(flat))
    assert len(result.related[SONGS[0].id]) == 3


def test_recommendations_use_the_embedding_cosine_and_same_genre_first():
    service, _ = _service()
    rec = service.recommender
    sims = rec.similar(SONGS[0].id)
    m = service.retriever.index.matrix
    assert np.allclose(sims, np.clip(m @ m[0], 0, 1))
    picks = rec.recommend([SONGS[0].id], k=3)[SONGS[0].id]
    assert [s for _, s in picks] == sorted((s for _, s in picks), reverse=True)
    assert all(next(x for x in SONGS if x.id == c).genre == SONGS[0].genre for c, _ in picks)


def test_below_the_minimum_similarity_there_is_no_match():
    service, _ = _service(min_score=0.99)
    result = service.search("xyzqerty")
    assert result.no_match and result.results == []


def test_genre_filter_works_with_embeddings():
    service, _ = _service()
    result = service.search("noche amor ciudad", genre="hiphop")
    assert result.results and all(r.song.genre == "hiphop" for r in result.results)


# --- API: ?model=tfidf|embed (contract-proposal §2) ---

from fastapi.testclient import TestClient  # noqa: E402

from app.api.main import create_app  # noqa: E402
from app.benchmarks.pipeline import build_search_service  # noqa: E402
from tests.test_api import FakeSearchLog, _check_contract  # noqa: E402


def _client(with_embed=True, log=None):
    tfidf = build_search_service(SONGS, TextPreprocessor())
    embed = _service()[0] if with_embed else None
    return TestClient(create_app(tfidf, log or FakeSearchLog(), cors_origins=["http://localhost:5173"],
                                 embed_service=embed))


def test_model_embed_answers_with_the_same_contract_and_its_model_name():
    client = _client()
    body = client.get("/api/search", params={"q": "corazón roto de amor en la ciudad", "model": "embed"}).json()
    _check_contract(body)
    assert body["meta"]["model"].startswith("embed-cosine") and body["results"]
    posted = client.post("/api/search", json={"query": "corazón roto de amor en la ciudad", "model": "embed"}).json()
    assert posted["results"] == body["results"]


def test_default_model_is_still_tfidf():
    body = _client().get("/api/search", params={"q": "amor"}).json()
    assert body["meta"]["model"].startswith("tfidf-cosine")


def test_unknown_model_is_a_422_and_missing_embed_is_a_503():
    assert _client().get("/api/search", params={"q": "amor", "model": "bert"}).status_code == 422
    assert _client(with_embed=False).get("/api/search", params={"q": "amor", "model": "embed"}).status_code == 503


def test_embed_searches_are_logged_with_their_model():
    log = FakeSearchLog()
    _client(log=log).get("/api/search", params={"q": "amor", "model": "embed"})
    assert log.entries[0].model.startswith("embed-cosine")


def test_health_lists_the_available_models():
    assert _client().get("/api/health").json()["models"] == ["tfidf", "embed"]
    assert _client(with_embed=False).get("/api/health").json()["models"] == ["tfidf"]


def test_embed_service_config_comes_from_the_environment():
    from app.api.main import load_embed_service

    made = []
    factory = lambda key, min_score: made.append((key, min_score)) or "svc"  # noqa: E731
    assert load_embed_service({}, factory) == "svc" and made[-1][0] == "qwen3"
    assert load_embed_service({"EMBED_MODEL": "minilm", "EMBED_MIN_SCORE": "0.4"}, factory) == "svc"
    assert made[-1] == ("minilm", 0.4)
    assert load_embed_service({"EMBED_MODEL": "off"}, factory) is None and len(made) == 2


def test_missing_vectors_leave_only_tfidf():
    from app.api.main import load_embed_service

    def no_vectors(key, min_score):
        raise LookupError("faltan vectores: ejecuta python -m app.cli embed")

    assert load_embed_service({}, no_vectors) is None
