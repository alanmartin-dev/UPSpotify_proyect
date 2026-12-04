import os

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infra.db import init_db, make_engine
from app.infra.orm import Song
from app.retrieval.build_index import build_index
from app.retrieval.tfidf import TfidfIndex

pytestmark = pytest.mark.integration


@pytest.fixture()
def engine():
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_embeddings, search_log, experiment_runs, songs CASCADE"))
    init_db(eng)
    with Session(eng) as s:
        for ext, clean in [("a", "numb linkin park tire want"), ("b", "corazon rot amor amor"), ("c", None)]:
            s.add(Song(source="itunes", external_id=ext, title=ext, artist="x", genre="rock", lyrics="l",
                       language="es", content_hash=ext, clean_text=clean))
        s.commit()
    yield eng
    eng.dispose()


def test_build_index_uses_preprocessed_songs_and_saves_a_loadable_artifact(engine, tmp_path):
    summary = build_index(engine, tmp_path)

    idx = TfidfIndex.load(tmp_path)
    assert summary["n_docs"] == 2 and summary["pending_preprocess"] == 1
    assert len(idx.song_ids) == 2
    assert "amor" in idx.terms and "numb" in idx.terms
    assert idx.meta["corpus_sha256"] == summary["corpus_sha256"]
    assert idx.scores(["amor"]).argmax() == 1


def test_build_index_also_saves_an_aligned_title_index(engine, tmp_path):
    build_index(engine, tmp_path)
    doc, title = TfidfIndex.load(tmp_path), TfidfIndex.load(tmp_path, name="tfidf_title")
    assert title.song_ids == doc.song_ids
    assert set(title.terms) <= {"es:a", "es:b"}  # títulos de las canciones de prueba


def test_build_index_is_deterministic(engine, tmp_path):
    build_index(engine, tmp_path / "a")
    build_index(engine, tmp_path / "b")
    a, b = TfidfIndex.load(tmp_path / "a"), TfidfIndex.load(tmp_path / "b")
    assert a.terms == b.terms and a.song_ids == b.song_ids
    assert (a.matrix != b.matrix).nnz == 0
