"""Implementación del puerto SearchLog: una fila de search_log por búsqueda."""

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.domain.models import SearchLogEntry
from app.infra.orm import SearchLog


class PostgresSearchLog:
    def __init__(self, engine: Engine):
        self.engine = engine

    def record(self, entry: SearchLogEntry) -> None:
        with Session(self.engine) as session, session.begin():
            session.add(SearchLog(query=entry.query, query_clean=" ".join(entry.terms) or None, model=entry.model,
                                  origin=entry.origin, transcription=entry.transcription, latency_ms=entry.latency_ms, top_ids=list(entry.top_ids)))
