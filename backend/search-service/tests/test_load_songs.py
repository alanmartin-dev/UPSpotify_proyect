import csv
import os

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.infra.db import init_db, make_engine
from app.infra.orm import Song
from app.ingest.build_dataset import CSV_COLUMNS
from app.ingest.load_songs import load_songs

pytestmark = pytest.mark.integration

LYRICS = "I'm tired of being what you want me to be " * 8


def _row(ext, title="Numb", lyrics=LYRICS, year="2003"):
    return {
        "source": "itunes", "external_id": ext, "title": title, "artist": "LINKIN PARK", "album": "Meteora",
        "genre": "rock", "source_genre": "Hard Rock", "year": year, "duration_ms": "187508",
        "cover_url": "c", "preview_url": "p", "external_url": "e", "lyrics": lyrics,
        "lyrics_source": "lrclib", "language": "en", "seed_artist": "Linkin Park",
    }


def _write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.fixture()
def engine():
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_embeddings, search_log, experiment_runs, songs CASCADE"))
    init_db(eng)
    yield eng
    eng.dispose()


def test_first_load_inserts_every_row_with_typed_columns(engine, tmp_path):
    src = _write(tmp_path / "c.csv", [_row("1"), _row("2", title="Faint", year="")])

    assert load_songs(engine, src) == {"inserted": 2, "updated": 0, "unchanged": 0, "deleted": 0}

    with Session(engine) as s:
        numb = s.scalars(select(Song).where(Song.external_id == "1")).one()
        faint = s.scalars(select(Song).where(Song.external_id == "2")).one()
    assert (numb.title, numb.artist, numb.genre, numb.language) == ("Numb", "LINKIN PARK", "rock", "en")
    assert numb.year == 2003 and numb.duration_ms == 187508
    assert numb.lyrics == LYRICS and len(numb.content_hash) == 64
    assert numb.clean_text is None
    assert faint.year is None


def test_second_load_of_the_same_csv_changes_nothing(engine, tmp_path):
    src = _write(tmp_path / "c.csv", [_row("1"), _row("2", title="Faint")])
    load_songs(engine, src)
    with Session(engine) as s:
        before = {x.external_id: x.updated_at for x in s.scalars(select(Song))}

    assert load_songs(engine, src) == {"inserted": 0, "updated": 0, "unchanged": 2, "deleted": 0}

    with Session(engine) as s:
        assert {x.external_id: x.updated_at for x in s.scalars(select(Song))} == before


def test_changed_lyrics_update_the_hash_and_reset_clean_text(engine, tmp_path):
    load_songs(engine, _write(tmp_path / "a.csv", [_row("1")]))
    with Session(engine) as s:
        s.execute(update(Song).values(clean_text="ya procesado"))
        s.commit()
        old_hash = s.scalars(select(Song.content_hash)).one()

    result = load_songs(engine, _write(tmp_path / "b.csv", [_row("1", lyrics=LYRICS + " new verse")]))

    assert result == {"inserted": 0, "updated": 1, "unchanged": 0, "deleted": 0}
    with Session(engine) as s:
        song = s.scalars(select(Song)).one()
    assert song.content_hash != old_hash
    assert song.lyrics.endswith("new verse")
    assert song.clean_text is None


def test_rows_removed_from_the_csv_are_deleted_from_the_db(engine, tmp_path):
    load_songs(engine, _write(tmp_path / "a.csv", [_row("1"), _row("2", title="Faint")]))

    result = load_songs(engine, _write(tmp_path / "b.csv", [_row("1")]))

    assert result == {"inserted": 0, "updated": 0, "unchanged": 1, "deleted": 1}
    with Session(engine) as s:
        assert s.scalars(select(Song.external_id)).all() == ["1"]
