"""F6 — API HTTP (FastAPI). Solo traduce HTTP ↔ SearchService; la composición real está en create_default_app.

    GET  /api/health
    GET  /api/search?q=&topK=10&relatedK=3[&genre=rock|hiphop|electronic|all]
    POST /api/search  {"query", "topK", "relatedK", "genre"}

Arranque: uvicorn app.api.main:create_default_app --factory --host 0.0.0.0 --port 8000
"""

import logging
import os
import time
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.api.contract import search_response
from app.domain.models import SearchLogEntry
from app.domain.ports import SearchLog
from app.services.search_service import SearchService

logger = logging.getLogger("upspotify.api")

MAX_QUERY, MAX_TOP_K, MAX_RELATED_K = 500, 50, 10
DEFAULT_CORS = "http://localhost:5173"


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=MAX_QUERY)
    topK: int = Field(10, ge=1, le=MAX_TOP_K)
    relatedK: int = Field(3, ge=0, le=MAX_RELATED_K)
    genre: str | None = None


def create_app(service: SearchService, search_log: SearchLog, cors_origins: list[str]) -> FastAPI:
    app = FastAPI(title="UPSpotify search-service", version="0.6.0")
    app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])

    def run(req: SearchRequest) -> dict:
        start = time.perf_counter()
        try:
            result = service.search(req.query, k=req.topK, genre=req.genre or None, related_k=req.relatedK)
        except ValueError as e:  # género desconocido
            raise HTTPException(status_code=422, detail=str(e)) from e
        try:
            search_log.record(SearchLogEntry(query=req.query, terms=result.terms, model=result.model, origin="text",
                                             latency_ms=(time.perf_counter() - start) * 1000,
                                             top_ids=[r.song.id for r in result.results]))
        except Exception:  # el registro es auditoría: nunca debe tumbar una búsqueda
            logger.exception("no se pudo guardar search_log")
        return search_response(result)

    @app.get("/api/health")
    def health() -> dict:
        genres = sorted(set(service.songs.genres().values()))
        return {"status": "ok", "songs": len(service.retriever.song_ids), "model": service.model_name, "genres": genres}

    @app.get("/api/search")
    def search_get(q: Annotated[str, Query(min_length=1, max_length=MAX_QUERY)],
                   topK: Annotated[int, Query(ge=1, le=MAX_TOP_K)] = 10,
                   relatedK: Annotated[int, Query(ge=0, le=MAX_RELATED_K)] = 3,
                   genre: str | None = None) -> dict:
        return run(SearchRequest(query=q, topK=topK, relatedK=relatedK, genre=genre))

    @app.post("/api/search")
    def search_post(req: SearchRequest) -> dict:
        return run(req)

    return app


def create_default_app() -> FastAPI:
    """Composición de producción: índices de models/ y Postgres, cargados una sola vez al arrancar."""
    from app.cli import MODELS_DIR, make_tfidf_search_service
    from app.infra.db import make_engine
    from app.infra.search_log import PostgresSearchLog

    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", DEFAULT_CORS).split(",") if o.strip()]
    service = make_tfidf_search_service(os.getenv("MODELS_DIR", MODELS_DIR))
    return create_app(service, PostgresSearchLog(make_engine()), origins)
