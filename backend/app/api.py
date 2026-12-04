"""API REST (FastAPI). Ejecutar:  uvicorn app.api:app --host 0.0.0.0 --port 8000"""
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .engine import MODES, Engine

state = {}


@asynccontextmanager
async def lifespan(_):
    state["engine"] = Engine.load_or_build()
    print(f"[UPSpotify] {state['engine'].info()}")
    yield


app = FastAPI(title="UPSpotify API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    mode: Literal["tfidf", "embeddings", "hybrid"] = "hybrid"
    k: int = Field(10, ge=1, le=20)


@app.get("/api/health")
def health():
    e = state["engine"]
    return {"status": "ok", **e.info(), "modes": MODES,
            "intent": config.INTENT, "ngram": config.NGRAM, "line_lang": config.LINE_LANG}


@app.post("/api/search")
def search(body: SearchIn):  # def (no async): FastAPI lo ejecuta en un hilo y no bloquea el servidor
    return state["engine"].search(body.query.strip(), body.mode, body.k)


@app.get("/api/songs/{song_id}")
def song(song_id: int, full: bool = False):
    e = state["engine"]
    if not (0 <= song_id < len(e.songs)):
        raise HTTPException(404, "Canción no encontrada")
    s = dict(e.songs[song_id])
    if not full:
        s["lyrics"] = (s.get("lyrics") or "")[:600]
    return s


@app.get("/api/genres")
def genres():
    e = state["engine"]
    counts = {}
    for s in e.songs:
        counts[s.get("genre", "")] = counts.get(s.get("genre", ""), 0) + 1
    return {"genres": counts}


@app.post("/api/reload")
def reload_index(rebuild: bool = True):
    """Recarga el índice; con rebuild=true lo reconstruye desde el CSV (útil al reingestar)."""
    state["engine"] = Engine.load_or_build(force=rebuild)
    return {"status": "ok", **state["engine"].info()}


@app.post("/api/search/audio")
def search_audio(file: UploadFile = File(...), mode: str = Form("hybrid"), k: int = Form(10)):
    """Bonus de speech recognition. Requiere: pip install faster-whisper"""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise HTTPException(501, "Instala `faster-whisper` para buscar por audio: pip install faster-whisper")

    suffix = Path(file.filename or "audio.wav").suffix or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        path = tmp.name
    try:
        model = state.get("whisper")
        if model is None:
            model = WhisperModel("small", device="cpu", compute_type="int8")
            state["whisper"] = model
        segments, _ = model.transcribe(path, vad_filter=True)
        text = " ".join(seg.text.strip() for seg in segments).strip()
        if not text:
            raise HTTPException(422, "No se pudo transcribir el audio")
        result = state["engine"].search(text, mode, k)
        return {**result, "transcription": text}
    finally:
        try:
            Path(path).unlink(missing_ok=True)
        except Exception:
            pass


dist = config.ROOT / "frontend" / "dist"  # el build de React se sirve desde la misma app
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
else:
    @app.get("/")
    def root():
        """Sin frontend, la raíz muestra cómo probar la API."""
        return {"app": "UPSpotify API", "docs": "/docs", "health": "/api/health",
                "search": "POST /api/search", "example": {"query": "música ligera", "mode": "hybrid", "k": 10}}
