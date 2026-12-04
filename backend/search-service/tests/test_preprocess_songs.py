import csv
import os

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.infra.db import init_db, make_engine
from app.infra.orm import Song
from app.ingest.build_dataset import CSV_COLUMNS
from app.ingest.load_songs import load_songs
from app.nlp.preprocess import TextPreprocessor
from app.nlp.preprocess_songs import preprocess_songs

pytestmark = pytest.mark.integration


def _row(ext, title, lyrics, language):
    return {"source": "itunes", "external_id": ext, "title": title, "artist": "Artista", "album": "A",
            "genre": "rock", "source_genre": "Rock", "year": "2000", "duration_ms": "1", "cover_url": "c",
            "preview_url": "p", "external_url": "e", "lyrics": lyrics, "lyrics_source": "lrclib",
            "language": language, "seed_artist": "Artista"}


@pytest.fixture()
def engine(tmp_path):
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_embeddings, search_log, experiment_runs, songs CASCADE"))
    init_db(eng)
    src = tmp_path / "c.csv"
    with src.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        w.writerow(_row("1", "Numb", "I'm tired of being what you want me to be", "en"))
        w.writerow(_row("2", "Corazón", "Mi corazón está roto de amor", "es"))
    load_songs(eng, src)
    yield eng
    eng.dispose()


def _clean(engine):
    with Session(engine) as s:
        return dict(s.execute(select(Song.external_id, Song.clean_text)).all())


def test_fills_clean_text_with_title_artist_and_lyrics_in_the_song_language(engine):
    assert preprocess_songs(engine, TextPreprocessor()) == {"processed": 2, "pending_before": 2}
    clean = _clean(engine)
    assert clean["1"] == "en:numb en:artista en:tire en:want en:tire_want"
    assert clean["2"] == "es:corazon es:artist es:corazon es:rot es:amor es:corazon_rot es:rot_amor"


def test_second_run_only_processes_songs_still_pending(engine):
    preprocess_songs(engine, TextPreprocessor())
    assert preprocess_songs(engine, TextPreprocessor()) == {"processed": 0, "pending_before": 0}

    with Session(engine) as s:
        s.execute(update(Song).where(Song.external_id == "2").values(clean_text=None))
        s.commit()
    assert preprocess_songs(engine, TextPreprocessor()) == {"processed": 1, "pending_before": 1}


def test_reprocess_all_recomputes_every_song(engine):
    preprocess_songs(engine, TextPreprocessor())
    assert preprocess_songs(engine, TextPreprocessor(), reprocess_all=True) == {"processed": 2, "pending_before": 0}
