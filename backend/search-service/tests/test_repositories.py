import os

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.domain.models import SongRecord
from app.infra.db import init_db, make_engine
from app.infra.orm import Song
from app.infra.repositories import InMemorySongRepository, PostgresSongRepository


@pytest.fixture()
def engine():
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_embeddings, search_log, experiment_runs, songs CASCADE"))
    init_db(eng)
    yield eng
    eng.dispose()


@pytest.mark.integration
def test_postgres_and_in_memory_repositories_return_the_same_records(engine):
    with Session(engine) as s:
        s.add_all([
            Song(source="itunes", external_id="1", title="Numb", artist="LINKIN PARK", album="Meteora", genre="rock",
                 year=2003, duration_ms=187508, cover_url="c", preview_url="p", external_url="e",
                 lyrics="I'm tired", language="en", content_hash="h1"),
            Song(source="itunes", external_id="2", title="Tú", artist="Los Bunkers", genre="rock",
                 lyrics="letra", language="es", content_hash="h2"),
        ])
        s.commit()
        ids = [x for (x,) in s.execute(text("SELECT id FROM songs ORDER BY id"))]

    from_db = PostgresSongRepository(engine).get_many(ids + [999999])
    in_memory = InMemorySongRepository(list(from_db.values())).get_many(ids + [999999])

    assert set(from_db) == set(ids) and from_db == in_memory
    numb = from_db[ids[0]]
    assert isinstance(numb, SongRecord)
    assert (numb.title, numb.year, numb.duration_ms, numb.preview_url) == ("Numb", 2003, 187508, "p")
    assert from_db[ids[1]].year is None


@pytest.mark.integration
def test_both_repositories_give_the_genre_of_every_song(engine):
    with Session(engine) as s:
        s.add_all([Song(source="itunes", external_id=e, title=e, artist="a", genre=g, lyrics="l", language="en",
                        content_hash=e) for e, g in [("1", "rock"), ("2", "hiphop")]])
        s.commit()
    from_db = PostgresSongRepository(engine)
    in_memory = InMemorySongRepository(list(from_db.get_many(list(from_db.genres())).values()))
    assert sorted(from_db.genres().values()) == ["hiphop", "rock"]
    assert from_db.genres() == in_memory.genres()
