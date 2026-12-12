"""F8 — Vectores en pgvector (tabla song_embeddings): cálculo incremental y búsqueda exacta <=>."""

import os

import numpy as np
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.embeddings.index import EmbeddingIndex, chunks_of
from app.embeddings.store import build_embeddings, export_embeddings, import_embeddings, load_index, pgvector_top
from app.infra.db import init_db, make_engine
from app.infra.orm import Song, SongChunkEmbedding, SongEmbedding
from tests.test_embeddings import HashEmbedder

pytestmark = pytest.mark.integration

LYRICS = ["corazón roto de amor\n\nsegunda estrofa\ncon dos líneas", "noche de rock y guitarra", "dance all night in the city", "amor eterno en la ciudad",
          "rimas del barrio", "electric love tonight"]


@pytest.fixture()
def engine():
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_chunk_embeddings, song_embeddings, search_log, experiment_runs, songs CASCADE"))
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
    assert build_embeddings(engine, emb, batch_size=4)["computed"] == 0 and emb.encoded == 6 + 7  # canciones + estrofas
    with engine.begin() as conn:  # una canción cambia de letra → nuevo content_hash
        conn.execute(text("UPDATE songs SET lyrics = 'otra letra', content_hash = 'nuevo' WHERE external_id = '2'"))
    assert build_embeddings(engine, emb, batch_size=4)["computed"] == 1 and emb.encoded == 13 + 2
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
        conn.execute(text("DELETE FROM song_chunk_embeddings"))
        conn.execute(text("UPDATE songs SET id = id + 100"))
        conn.execute(text("UPDATE songs SET lyrics = 'otra letra', content_hash = 'nuevo' WHERE external_id = '2'"))
    out = import_embeddings(engine, path, emb.model_name, revision="r1")
    assert out == {"model": "hash-64", "imported": 5, "already": 0, "not_in_file": 1, "chunks": 6}
    with pytest.raises(LookupError):  # la canción que cambió falta: `embed` la calcula
        load_index(engine, emb.model_name)
    assert build_embeddings(engine, emb, batch_size=4)["computed"] == 1
    with engine.begin() as conn:
        changed = conn.execute(text("SELECT id FROM songs WHERE external_id = '2'")).scalar_one()
    after = load_index(engine, emb.model_name)
    keep = [i for i, sid in enumerate(after.song_ids) if sid != changed]
    assert np.allclose(after.matrix[keep], np.delete(before.matrix, changed - 101, axis=0), atol=1e-3)
    assert import_embeddings(engine, path, emb.model_name, revision="r1")["already"] == 5
    assert load_index(engine, emb.model_name).chunks.shape == (7, 64)  # 6 importadas + 1 de `embed`


def test_import_refuses_vectors_of_another_model_or_model_version(engine, tmp_path):
    emb = HashEmbedder()
    build_embeddings(engine, emb, batch_size=4)
    path = tmp_path / "hash.npz"
    export_embeddings(engine, emb.model_name, path, revision="r1")
    with pytest.raises(ValueError, match="otro"):
        import_embeddings(engine, path, "otro-modelo", revision="r1")
    with pytest.raises(ValueError, match="r2"):
        import_embeddings(engine, path, emb.model_name, revision="r2")


def _chunks(engine):
    with Session(engine) as s:
        return s.query(SongChunkEmbedding).order_by(SongChunkEmbedding.song_id, SongChunkEmbedding.chunk_no).all()


def test_build_also_stores_one_vector_per_stanza_and_replaces_them_when_lyrics_change(engine):
    emb = CountingEmbedder()
    build_embeddings(engine, emb, batch_size=4)
    rows = _chunks(engine)
    assert len(rows) == sum(len(chunks_of(x)) for x in LYRICS) == 7
    assert [r.chunk_no for r in rows[:2]] == [0, 1] and len({r.content_hash for r in rows}) == 6
    with engine.begin() as conn:
        conn.execute(text("UPDATE songs SET lyrics = 'otra letra', content_hash = 'nuevo' WHERE external_id = '0'"))
    build_embeddings(engine, emb, batch_size=4)
    rows = _chunks(engine)
    assert len(rows) == 6 and "h0" not in {r.content_hash for r in rows}


def test_songs_with_a_vector_but_no_stanzas_are_completed_by_build(engine):
    """Vectores de antes de las estrofas (o un .npz viejo): `embed` calcula solo lo que falta."""
    emb = CountingEmbedder()
    build_embeddings(engine, emb, batch_size=4)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM song_chunk_embeddings"))
    assert build_embeddings(engine, emb, batch_size=4)["computed"] == 6 and len(_chunks(engine)) == 7


def test_load_index_includes_the_stanzas_of_each_song(engine):
    emb = HashEmbedder()
    build_embeddings(engine, emb, batch_size=4)
    index = load_index(engine, emb.model_name)
    assert index.chunks.shape == (7, 64)
    assert sorted(np.bincount(index.chunk_rows).tolist()) == [1, 1, 1, 1, 1, 2]
    first = index.song_ids.index(min(index.song_ids))
    assert np.allclose(index.chunks[index.chunk_rows == first][1], emb._vec("segunda estrofa\ncon dos líneas"), atol=1e-6)
