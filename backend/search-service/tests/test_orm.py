import os

import numpy as np
import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infra.db import make_engine, init_db
from app.infra.orm import ExperimentRun, SearchLog, Song, SongEmbedding

SEED = 42
pytestmark = pytest.mark.integration


@pytest.fixture()
def engine():
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_embeddings, search_log, experiment_runs, songs CASCADE"))
    init_db(eng)
    yield eng
    eng.dispose()


def _song(external_id: str, **kw) -> Song:
    return Song(
        source="itunes", external_id=external_id, title=kw.get("title", "Numb"),
        artist="Linkin Park", genre="rock", lyrics="I'm tired of being what you want me to be",
        content_hash=f"h{external_id}",
    )


def test_init_db_creates_the_four_tables_and_pgvector(engine):
    tables = set(inspect(engine).get_table_names())
    assert {"songs", "song_embeddings", "search_log", "experiment_runs"} <= tables
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1 FROM pg_extension WHERE extname='vector'")).scalar() == 1


def test_init_db_is_idempotent(engine):
    init_db(engine)
    assert "songs" in inspect(engine).get_table_names()


def test_song_is_unique_per_source_and_external_id(engine):
    with Session(engine) as s:
        s.add_all([_song("1"), _song("1", title="Otra")])
        with pytest.raises(IntegrityError):
            s.commit()


def test_embeddings_are_searchable_by_cosine_distance(engine):
    rng = np.random.default_rng(SEED)
    vectors = rng.normal(size=(3, 1024))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    with Session(engine) as s:
        songs = [_song(str(i)) for i in range(3)]
        s.add_all(songs)
        s.flush()
        for song, vec in zip(songs, vectors):
            s.add(SongEmbedding(song_id=song.id, model_name="test", embedding=vec.tolist(), content_hash=song.content_hash))
        s.commit()

        query = vectors[1] + 0.01 * rng.normal(size=1024)
        nearest = s.scalars(
            select(SongEmbedding.song_id).order_by(SongEmbedding.embedding.cosine_distance(query.tolist())).limit(1)
        ).one()
        assert nearest == songs[1].id


def test_search_log_and_experiment_run_store_arrays_and_json(engine):
    with Session(engine) as s:
        s.add(SearchLog(query="numb", query_clean="numb", model="tfidf", origin="text", latency_ms=3.2, top_ids=[3, 1, 2]))
        s.add(ExperimentRun(name="smoke", seed=SEED, params={"n": 5}, metrics={"p@10": 0.7}, env={"cpu": "x"}))
        s.commit()
        assert s.scalars(select(SearchLog.top_ids)).one() == [3, 1, 2]
        assert s.scalars(select(ExperimentRun.metrics)).one() == {"p@10": 0.7}
