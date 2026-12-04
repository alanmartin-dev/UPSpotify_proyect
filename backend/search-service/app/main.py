"""F5 — Servicio REST con FastAPI para búsqueda TF-IDF + recomendaciones K-Means."""

from collections import Counter
from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.infra.db import make_engine
from app.infra.orm import SearchLog
from app.nlp.preprocess import normalize
from app.retrieval.build_index import build_dual_index_and_clusters
from app.retrieval.engine import SearchEngine
from app.schemas import (
    GenreItem,
    GenresResponse,
    HealthResponse,
    SearchResponse,
    SongDetailOut,
)

logger = logging.getLogger("upspotify.api")

VALID_GENRES = {"electronic", "hiphop", "rock", "all"}
VALID_ORIGINS = {"text", "voice", "api"}


def _log_search_safe(
    db_engine: Engine,
    query: str,
    origin: str,
    latency_ms: float,
    top_ids: list[int],
    transcription: str | None = None,
) -> None:
    """Inserta una fila en search_log respetando las columnas exactas de orm.py."""
    try:
        entry = SearchLog(
            query=query,
            query_clean=normalize(query) or None,
            model="tfidf_dual+kmeans_k9",
            origin=origin[:16],
            transcription=transcription,
            latency_ms=float(latency_ms),
            top_ids=top_ids,
        )
        with Session(db_engine) as session:
            session.add(entry)
            session.commit()
    except Exception as exc:  # pragma: no cover - no romper la búsqueda si falla BD
        logger.warning("No se pudo guardar SearchLog: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    models_dir = Path(os.getenv("MODELS_DIR", "/workspace/models_v2"))
    db_engine = make_engine()

    if not (models_dir / "search_tfidf" / "tfidf.npz").exists():
        logger.info("Artefactos no encontrados en %s; construyendo índices...", models_dir)
        build_dual_index_and_clusters(db_engine, models_dir, n_clusters=9, title_boost=2)

    app.state.db_engine = db_engine
    app.state.search_engine = SearchEngine.load_from_dir(models_dir, db_engine)
    yield
    db_engine.dispose()


app = FastAPI(
    title="UPSpotify Search & Recommendation API",
    version="1.0.0",
    description="Búsqueda léxica TF-IDF + Recomendación lírica con K-Means (Top 10 + Top 3).",
    lifespan=lifespan,
)

cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False if cors_origins == ["*"] else True,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health(request: Request) -> HealthResponse:
    eng: SearchEngine = request.app.state.search_engine
    n_clusters = int(eng.cluster_model.meta.get("n_clusters", eng.cluster_model.centroids.shape[0]))
    return HealthResponse(
        status="ok",
        n_songs=len(eng.catalog),
        n_clusters=n_clusters,
        search_terms=len(eng.search_index.terms),
        rec_terms=len(eng.rec_index.terms),
    )


@app.get("/genres", response_model=GenresResponse, tags=["catalog"])
def list_genres(request: Request) -> GenresResponse:
    eng: SearchEngine = request.app.state.search_engine
    counts = Counter(meta.genre for meta in eng.catalog.values())
    items = [GenreItem(genre=g, count=counts[g]) for g in sorted(counts)]
    return GenresResponse(genres=items)


@app.get("/search", response_model=SearchResponse, tags=["search"])
def search_songs(
    request: Request,
    q: str = Query(..., description="Texto libre: título, artista o fragmento de letra"),
    genre: str | None = Query(None, description="Filtro opcional: electronic, hiphop, rock o all"),
    top_k: int = Query(10, ge=1, le=50, description="Máximo de resultados principales"),
    origin: str = Query("text", description="Origen de la consulta para search_log (text o voice)"),
) -> SearchResponse:
    normalized_genre = genre.strip().lower() if genre else None
    if normalized_genre and normalized_genre not in VALID_GENRES:
        raise HTTPException(
            status_code=422,
            detail=f"Género inválido '{genre}'. Valores permitidos: electronic, hiphop, rock, all.",
        )

    clean_origin = origin.strip().lower() if origin else "text"
    if clean_origin not in VALID_ORIGINS:
        clean_origin = "text"

    eng: SearchEngine = request.app.state.search_engine
    out = eng.search(query=q, genre=normalized_genre, top_k=top_k)

    top_ids = [item["id"] for item in out["results"]]
    _log_search_safe(
        db_engine=request.app.state.db_engine,
        query=q,
        origin=clean_origin,
        latency_ms=out["latency_ms"],
        top_ids=top_ids,
    )

    return SearchResponse(
        query=out["query"],
        genre=normalized_genre,
        total=len(out["results"]),
        latency_ms=out["latency_ms"],
        terms=out["terms"],
        results=out["results"],
    )


@app.get("/songs/{song_id}", response_model=SongDetailOut, tags=["catalog"])
def get_song_detail(song_id: int, request: Request) -> SongDetailOut:
    eng: SearchEngine = request.app.state.search_engine
    meta = eng.catalog.get(song_id)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Canción con id={song_id} no encontrada.")

    row_idx = eng._row_by_id[song_id]
    cluster_id = int(eng.cluster_model.labels[row_idx])
    recs = eng._recommend_top3(song_id, excluded_ids={song_id})

    return SongDetailOut(
        id=meta.id,
        title=meta.title,
        artist=meta.artist,
        album=meta.album,
        genre=meta.genre,
        language=meta.language,
        cluster_id=cluster_id,
        lyrics=meta.lyrics,
        cover_url=meta.cover_url,
        preview_url=meta.preview_url,
        external_url=meta.external_url,
        recommendations=recs,
    )