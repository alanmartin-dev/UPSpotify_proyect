"""F8 — Vectores en pgvector (tabla song_embeddings): cálculo incremental y búsqueda exacta <=>."""

import os

import numpy as np
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.embeddings.index import EmbeddingIndex
from app.embeddings.store import build_embeddings, export_embeddings, import_embeddings, load_index, pgvector_top
from app.infra.db import init_db, make_engine
from app.infra.orm import Song, SongEmbedding
from tests.test_embeddings import HashEmbedder

pytestmark = pytest.mark.integration

LYRICS = ["corazón roto de amor", "noche de rock y guitarra", "dance all night in the city", "amor eterno en la ciudad",
          "rimas del barrio", "electric love tonight"]


@pytest.fixture()
def engine():
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_embeddings, search_log, experiment_runs, songs CASCADE"))
    init_db(eng)
    with Session(eng) as s:
        s.add_all([Song(source="itunes", external_id=str(i), title=f"Canción {i}", artist=f"Artista {i}",
                        genre="rock", lyrics=lyric, language="es", content_hash=f"h{i}")
                   for i, lyric in enumerate(LYRICS)])
        s.commit()
    yield eng
    eng.dispose()


class CountingEmbedder(HashEmbedder):
    def __init__(self):
        super().__init__()
        self.encoded = 0

    def encode_documents(self, texts, batch_size=4):
        self.encoded += len(texts)
        return super().encode_documents(texts, batch_size)


def test_build_computes_only_missing_or_changed_songs(engine):
    emb = CountingEmbedder()
    assert build_embeddings(engine, emb, batch_size=4) == {"model": "hash-64", "total": 6, "computed": 6, "skipped": 0}
    assert build_embeddings(engine, emb, batch_size=4)["computed"] == 0 and emb.encoded == 6
    with engine.begin() as conn:  # una canción cambia de letra → nuevo content_hash
        conn.execute(text("UPDATE songs SET lyrics = 'otra letra', content_hash = 'nuevo' WHERE external_id = '2'"))
    assert build_embeddings(engine, emb, batch_size=4)["computed"] == 1 and emb.encoded == 7
    with Session(engine) as s:
        rows = s.query(SongEmbedding).all()
    assert len(rows) == 6 and {r.model_name for r in rows} == {"hash-64"}
    assert all(abs(np.linalg.norm(np.asarray(r.embedding)) - 1) < 1e-5 for r in rows)


def test_load_index_is_aligned_with_song_ids_and_fails_if_vectors_are_missing(engine):
    emb = HashEmbedder()
    with pytest.raises(LookupError, match="embed"):
        load_index(engine, emb.model_name)
    build_embeddings(engine, emb, batch_size=4)
    index = load_index(engine, emb.model_name)
    with Session(engine) as s:
        ids = [i for (i,) in s.execute(text("SELECT id FROM songs ORDER BY id"))]
    assert isinstance(index, EmbeddingIndex) and index.song_ids == ids and index.matrix.shape == (6, 64)


def test_pgvector_exact_search_gives_the_same_ranking_as_the_cosine_in_memory(engine):
    emb = HashEmbedder()
    build_embeddings(engine, emb, batch_size=4)
    index = load_index(engine, emb.model_name)
    q = emb.encode_query("amor en la ciudad")
    scores = index.matrix @ q
    in_memory = [index.song_ids[i] for i in np.lexsort((index.song_ids, -scores))][:3]
    db = pgvector_top(engine, emb.model_name, q, k=3)
    assert [song_id for song_id, _ in db] == in_memory
    assert np.allclose([s for _, s in db], sorted(scores, reverse=True)[:3], atol=1e-5)


def test_exported_vectors_rebuild_the_index_on_another_database_matched_by_content_hash(engine, tmp_path):
    """Lo que se sube a git: otra PC importa los vectores sin calcularlos (las ids de BD pueden cambiar)."""
    emb = HashEmbedder()
    build_embeddings(engine, emb, batch_size=4)
    before = load_index(engine, emb.model_name)
    path = tmp_path / "hash.npz"
    assert export_embeddings(engine, emb.model_name, path, revision="r1") == 6
    with engine.begin() as conn:  # "otra PC": sin vectores y con otro orden de ids
        conn.execute(text("DELETE FROM song_embeddings"))
        conn.execute(text("UPDATE songs SET id = id + 100"))
        conn.execute(text("UPDATE songs SET lyrics = 'otra letra', content_hash = 'nuevo' WHERE external_id = '2'"))
    out = import_embeddings(engine, path, emb.model_name, revision="r1")
    assert out == {"model": "hash-64", "imported": 5, "already": 0, "not_in_file": 1}
    with pytest.raises(LookupError):  # la canción que cambió falta: `embed` la calcula
        load_index(engine, emb.model_name)
    assert build_embeddings(engine, emb, batch_size=4)["computed"] == 1
    with engine.begin() as conn:
        changed = conn.execute(text("SELECT id FROM songs WHERE external_id = '2'")).scalar_one()
    after = load_index(engine, emb.model_name)
    keep = [i for i, sid in enumerate(after.song_ids) if sid != changed]
    assert np.allclose(after.matrix[keep], np.delete(before.matrix, changed - 101, axis=0), atol=1e-3)
    assert import_embeddings(engine, path, emb.model_name, revision="r1")["already"] == 5


def test_import_refuses_vectors_of_another_model_or_model_version(engine, tmp_path):
    emb = HashEmbedder()
    build_embeddings(engine, emb, batch_size=4)
    path = tmp_path / "hash.npz"
    export_embeddings(engine, emb.model_name, path, revision="r1")
    with pytest.raises(ValueError, match="otro"):
        import_embeddings(engine, path, "otro-modelo", revision="r1")
    with pytest.raises(ValueError, match="r2"):
        import_embeddings(engine, path, emb.model_name, revision="r2")
