import os

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.domain.models import SearchLogEntry
from app.infra.db import init_db, make_engine
from app.infra.orm import SearchLog
from app.infra.search_log import PostgresSearchLog

pytestmark = pytest.mark.integration


@pytest.fixture()
def engine():
    eng = make_engine(os.environ["TEST_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS song_embeddings, search_log, experiment_runs, songs CASCADE"))
    init_db(eng)
    yield eng
    eng.dispose()


def test_each_search_is_stored_as_one_row(engine):
    log = PostgresSearchLog(engine)
    log.record(SearchLogEntry(query="Corazón partío", terms=["es:corazon", "es:parti"], model="tfidf-cosine",
                              origin="text", latency_ms=12.5, top_ids=[3, 1, 2]))
    log.record(SearchLogEntry(query="xyz", terms=[], model="tfidf-cosine", origin="text", latency_ms=1.0, top_ids=[]))
    with Session(engine) as s:
        rows = s.scalars(select(SearchLog).order_by(SearchLog.id)).all()
    assert [(r.query, r.query_clean, r.origin, r.top_ids) for r in rows] == [
        ("Corazón partío", "es:corazon es:parti", "text", [3, 1, 2]), ("xyz", None, "text", [])]
    assert rows[0].latency_ms == 12.5 and rows[0].model == "tfidf-cosine" and rows[0].created_at is not None


def test_a_voice_search_stores_its_transcription(engine):
    PostgresSearchLog(engine).record(SearchLogEntry(query="de música ligera", terms=["es:music", "es:liger"],
                                                    model="tfidf-cosine", origin="voice", latency_ms=900.0,
                                                    top_ids=[7], transcription="de música ligera"))
    with Session(engine) as s:
        row = s.scalars(select(SearchLog)).one()
    assert (row.origin, row.transcription, row.top_ids) == ("voice", "de música ligera", [7])
