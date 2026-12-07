"""F6 — API HTTP (FastAPI). Solo traduce HTTP ↔ SearchService; la composición real está en create_default_app.

    GET  /api/health
    GET  /api/search?q=&topK=10&relatedK=3[&genre=rock|hiphop|electronic|all]
    POST /api/search  {"query", "topK", "relatedK", "genre"}
    POST /api/search/audio  multipart: file + topK, relatedK, genre (F7, contract-proposal §3)
    model=tfidf (por defecto) | embed (F8: embeddings de Qwen3, contract-proposal §2) en las tres rutas de búsqueda

Arranque: uvicorn app.api.main:create_default_app --factory --host 0.0.0.0 --port 8000
"""

import logging
import os
import time
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.api.contract import search_response, track as track_response
from app.domain.models import SearchLogEntry
from app.domain.ports import SearchLog, Transcriber
from app.services.search_service import ALL_GENRES, SearchService

logger = logging.getLogger("upspotify.api")

MAX_QUERY, MAX_TOP_K, MAX_RELATED_K = 500, 50, 10
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # ≈ 30 s de audio holgado en cualquier formato del navegador
DEFAULT_CORS = "http://localhost:5173"
# Relevancia de TF-IDF (ver SearchService.min_score): sin canción con todas las palabras y mejor coseno < 0,12
# → «No se encontraron canciones relacionadas». 0 = nunca deja sin resultados (solo marca las débiles).
DEFAULT_MIN_SCORE = 0.12


def min_score_from_env(env) -> float:
    """SEARCH_MIN_SCORE entre 0 y 1; vacío o inválido → DEFAULT_MIN_SCORE."""
    try:
        value = float(env.get("SEARCH_MIN_SCORE", "") or DEFAULT_MIN_SCORE)
    except ValueError:
        return DEFAULT_MIN_SCORE
    return min(max(value, 0.0), 1.0)


def beam_size_from_env(env) -> int:
    """WHISPER_BEAM: 1 = greedy (más rápido), 5 = beam search (más preciso, por defecto). Inválido → 5."""
    try:
        return min(max(int(env.get("WHISPER_BEAM", "") or 5), 1), 10)
    except ValueError:
        return 5


MODELS = ("tfidf", "embed")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=MAX_QUERY)
    topK: int = Field(10, ge=1, le=MAX_TOP_K)
    relatedK: int = Field(3, ge=0, le=MAX_RELATED_K)
    genre: str | None = None
    model: str = "tfidf"


def create_app(service: SearchService, search_log: SearchLog, cors_origins: list[str],
               transcriber: Transcriber | None = None, embed_service: SearchService | None = None) -> FastAPI:
    """`service` = TF-IDF (literal 2). `embed_service` = el mismo proceso con embeddings (F8); None → model=embed da 503.
    `transcriber=None`: la búsqueda por voz responde 503 y el resto de la API funciona igual."""
    services = {"tfidf": service, "embed": embed_service}

    def pick(model: str) -> SearchService:
        if model not in MODELS:
            raise HTTPException(status_code=422, detail=f"modelo desconocido {model!r}; válidos: {', '.join(MODELS)}")
        if services[model] is None:
            raise HTTPException(status_code=503, detail=f"el modelo {model!r} no está disponible")
        return services[model]

    app = FastAPI(title="UPSpotify search-service", version="0.7.0")
    app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])

    def run(req: SearchRequest, origin: str = "text", transcription: str | None = None,
            start: float | None = None) -> dict:
        start = time.perf_counter() if start is None else start
        try:
            result = pick(req.model).search(req.query, k=req.topK, genre=req.genre or None, related_k=req.relatedK)
        except ValueError as e:  # género desconocido
            raise HTTPException(status_code=422, detail=str(e)) from e
        try:
            search_log.record(SearchLogEntry(query=req.query, terms=result.terms, model=result.model, origin=origin,
                                             latency_ms=(time.perf_counter() - start) * 1000,
                                             top_ids=[r.song.id for r in result.results],
                                             transcription=transcription))
        except Exception:  # el registro es auditoría: nunca debe tumbar una búsqueda
            logger.exception("no se pudo guardar search_log")
        return search_response(result)

    @app.get("/api/health")
    def health() -> dict:
        genres = sorted(set(service.songs.genres().values()))
        return {"status": "ok", "songs": len(service.retriever.song_ids), "model": service.model_name, "genres": genres,
                "voice": transcriber.model_name if transcriber else None,
                "models": [m for m in MODELS if services[m] is not None]}

    @app.get("/api/catalog")
    def catalog(limit: Annotated[int, Query(ge=1, le=50)] = 11) -> dict:
        """Canciones reales del catálogo cargado, para las secciones de descubrimiento del front."""
        song_ids = service.retriever.song_ids[:limit]
        songs = service.songs.get_many(song_ids)
        tracks = [track_response(songs[song_id]) for song_id in song_ids if song_id in songs]
        return {"tracks": tracks, "total": len(service.retriever.song_ids)}

    @app.get("/api/search")
    def search_get(q: Annotated[str, Query(min_length=1, max_length=MAX_QUERY)],
                   topK: Annotated[int, Query(ge=1, le=MAX_TOP_K)] = 10,
                   relatedK: Annotated[int, Query(ge=0, le=MAX_RELATED_K)] = 3,
                   genre: str | None = None, model: str = "tfidf") -> dict:
        return run(SearchRequest(query=q, topK=topK, relatedK=relatedK, genre=genre, model=model))

    @app.post("/api/search")
    def search_post(req: SearchRequest) -> dict:
        return run(req)

    @app.post("/api/search/audio")
    def search_audio(file: Annotated[UploadFile, File()],
                     topK: Annotated[int, Form(ge=1, le=MAX_TOP_K)] = 10,
                     relatedK: Annotated[int, Form(ge=0, le=MAX_RELATED_K)] = 3,
                     genre: Annotated[str | None, Form()] = None,
                     model: Annotated[str, Form()] = "tfidf") -> dict:
        """Audio → texto (Whisper) → la misma búsqueda que /api/search, con `transcription` en la respuesta."""
        if transcriber is None:
            raise HTTPException(status_code=503, detail="la búsqueda por voz no está disponible")
        chosen = pick(model)  # validar antes de gastar segundos transcribiendo
        audio = file.file.read(MAX_AUDIO_BYTES + 1)
        if not audio:
            raise HTTPException(status_code=400, detail="el archivo de audio está vacío")
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail=f"el audio supera {MAX_AUDIO_BYTES // (1024 * 1024)} MB")
        if genre and genre != ALL_GENRES:
            try:
                chosen.genre_mask(genre)
            except ValueError as e:
                raise HTTPException(status_code=422, detail=str(e)) from e
        start = time.perf_counter()
        try:
            heard = transcriber.transcribe(audio)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        transcribe_ms = (time.perf_counter() - start) * 1000
        text = heard.text[:MAX_QUERY]
        body = run(SearchRequest.model_construct(query=text, topK=topK, relatedK=relatedK, genre=genre, model=model),
                   origin="voice", transcription=heard.text, start=start)
        body["transcription"] = heard.text
        body["meta"].update(transcriber=transcriber.model_name, language=heard.language,
                            transcribeMs=round(transcribe_ms, 2), audioSeconds=round(heard.duration_s, 2))
        return body

    return app


def load_transcriber(env, factory=None) -> Transcriber | None:
    """WHISPER_MODEL (tiny|base|small|…; "off" = sin voz), WHISPER_VAD (1 = filtro de silencios) y
    WHISPER_BEAM (1 = más rápido).
    Si el modelo no carga (sin red para descargarlo, sin memoria…), la API arranca igual sin voz (503)."""
    model = env.get("WHISPER_MODEL", "small").strip()
    if model.lower() in ("", "off", "none"):
        return None
    if factory is None:
        from app.speech.whisper import WhisperTranscriber as factory
    try:
        return factory(model, vad_filter=env.get("WHISPER_VAD", "0") == "1", languages=("es", "en"),
                       beam_size=beam_size_from_env(env))
    except Exception:
        logger.exception("no se pudo cargar Whisper %r: búsqueda por voz desactivada", model)
        return None


def load_embed_service(env, factory=None, importer=None) -> SearchService | None:
    """EMBED_MODEL (qwen3 | minilm | off) y EMBED_MIN_SCORE (opcional). Si faltan los vectores, los importa de
    data/embeddings/<modelo>.npz; si aun así faltan o el modelo no carga, la API arranca solo con TF-IDF."""
    key = env.get("EMBED_MODEL", "qwen3").strip()
    if key.lower() in ("", "off", "none"):
        return None
    if factory is None:
        from app.cli import make_embed_search_service as factory
    min_score = float(env["EMBED_MIN_SCORE"]) if env.get("EMBED_MIN_SCORE") else None
    try:
        return factory(key, min_score)
    except LookupError:
        # Faltan los vectores en la base (no se corrió embed-import). Si el .npz del repo existe, se importa
        # solo (≈ 3 s, en vez de ≈ 80 min de `embed`) y se reintenta: así embeddings funciona sin pasos a mano.
        try:
            if (importer or import_saved_vectors)(key, env):
                return factory(key, min_score)
        except Exception:
            pass
        logger.exception("faltan los vectores de %r y no se pudieron importar: solo TF-IDF", key)
        return None
    except Exception:
        logger.exception("no se pudo cargar el modelo de embeddings %r: solo TF-IDF", key)
        return None


def import_saved_vectors(key: str, env) -> bool:
    """data/embeddings/<key>.npz → song_embeddings. False si el archivo no está."""
    from pathlib import Path

    from app.embeddings.model import MODELS
    from app.embeddings.store import import_embeddings
    from app.infra.db import init_db, make_engine

    path = Path(env.get("EMBED_VECTORS_DIR", "/workspace/data/embeddings")) / f"{key}.npz"
    if not path.exists():
        return False
    engine, spec = make_engine(), MODELS[key]
    init_db(engine)
    out = import_embeddings(engine, path, spec.hf_id, spec.revision)
    logger.info("vectores de %r importados de %s: %s", key, path, out)
    return True


def create_default_app() -> FastAPI:
    """Composición de producción: índices de models/ y Postgres, cargados una sola vez al arrancar."""
    from app.cli import MODELS_DIR, make_tfidf_search_service
    from app.infra.db import make_engine
    from app.infra.search_log import PostgresSearchLog

    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", DEFAULT_CORS).split(",") if o.strip()]
    service = make_tfidf_search_service(os.getenv("MODELS_DIR", MODELS_DIR), min_score=min_score_from_env(os.environ))
    return create_app(service, PostgresSearchLog(make_engine()), origins, transcriber=load_transcriber(os.environ),
                      embed_service=load_embed_service(os.environ))
