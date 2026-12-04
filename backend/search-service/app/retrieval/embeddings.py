"""F8 — Embeddings semánticos (SBERT + pgvector / tabla song_embeddings).

Permite capturar significado, sinónimos y estado de ánimo ('música triste', 'para entrenar')
como 4.ª rama del HybridRetriever y en el recomendador canción-canción.

Importación perezosa: `sentence_transformers` solo se importa cuando se instancia
`SentenceTransformerEncoder`, así el resto del servicio y los tests unitarios no requieren PyTorch.
"""

from typing import Protocol

import numpy as np
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.infra.orm import Song, SongEmbedding

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_MIN_SIMILARITY = 0.25
MAX_LYRICS_CHARS = 1500


class TextEncoder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray: ...


def embedding_text(title: str, artist: str, genre: str, lyrics: str) -> str:
    """Texto que se codifica en el vector semántico (título + artista + género + letra)."""
    body = (lyrics or "").strip()[:MAX_LYRICS_CHARS]
    return f"{title} — {artist} ({genre})\n{body}".strip()


class SentenceTransformerEncoder:
    """Envoltorio liviano sobre SentenceTransformer con vectores unitarios L2."""

    def __init__(self, model_name: str = DEFAULT_EMBEDDING_MODEL):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "Falta sentence-transformers. Instálalo con: pip install -r requirements-semantic.txt"
            ) from exc
        self.model_name = model_name
        self._model = SentenceTransformer(model_name)

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        vecs = self._model.encode(texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        return np.asarray(vecs, dtype=np.float32)


def _l2_normalize_rows(matrix: np.ndarray) -> np.ndarray:
    arr = np.asarray(matrix, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return arr / norms


def build_embeddings(
    engine: Engine,
    model_name: str = DEFAULT_EMBEDDING_MODEL,
    batch_size: int = 64,
    encoder: TextEncoder | None = None,
) -> dict:
    """Calcula y guarda en `song_embeddings` los vectores de canciones nuevas o modificadas."""
    with Session(engine) as session:
        songs = session.execute(
            select(Song.id, Song.title, Song.artist, Song.genre, Song.lyrics, Song.content_hash).order_by(Song.id)
        ).all()
        existing = dict(
            session.execute(
                select(SongEmbedding.song_id, SongEmbedding.content_hash).where(
                    SongEmbedding.model_name == model_name
                )
            ).all()
        )

    pending = [s for s in songs if existing.get(s.id) != s.content_hash]
    if not pending:
        return {"model": model_name, "total": len(songs), "computed": 0, "skipped": len(songs)}

    enc = encoder or SentenceTransformerEncoder(model_name)
    computed = 0
    for start in range(0, len(pending), batch_size):
        batch = pending[start : start + batch_size]
        texts = [embedding_text(s.title, s.artist, s.genre, s.lyrics) for s in batch]
        vectors = _l2_normalize_rows(enc.encode(texts))
        with Session(engine) as session:
            for song, vec in zip(batch, vectors):
                session.merge(
                    SongEmbedding(
                        song_id=song.id,
                        model_name=model_name,
                        embedding=vec.tolist(),
                        content_hash=song.content_hash,
                    )
                )
            session.commit()
        computed += len(batch)

    return {"model": model_name, "total": len(songs), "computed": computed, "skipped": len(songs) - computed}


class EmbeddingIndex:
    """Índice denso en memoria (N × D, L2-normalizado) para similitud coseno semántica."""

    def __init__(
        self,
        matrix: np.ndarray,
        song_ids: list[int],
        encoder: TextEncoder,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        min_similarity: float = DEFAULT_MIN_SIMILARITY,
    ):
        self.matrix = _l2_normalize_rows(matrix)
        self.song_ids = list(song_ids)
        self.encoder = encoder
        self.model_name = model_name
        self.min_similarity = min_similarity
        if len(self.song_ids) != self.matrix.shape[0]:
            raise ValueError("matrix y song_ids deben tener el mismo número de canciones")

    def scores(self, query_text: str) -> np.ndarray:
        """Coseno semántico en [0, 1]; debajo de `min_similarity` se pone a 0 para evitar ruido."""
        if not query_text.strip() or not self.song_ids:
            return np.zeros(len(self.song_ids), dtype=float)
        q_vec = _l2_normalize_rows(self.encoder.encode([query_text]))[0]
        raw = np.clip((self.matrix @ q_vec).astype(float), 0.0, 1.0)
        if self.min_similarity > 0:
            raw = np.where(raw >= self.min_similarity, raw, 0.0)
        return raw

    @classmethod
    def load_from_db(
        cls,
        engine: Engine,
        song_ids: list[int],
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        encoder: TextEncoder | None = None,
        min_similarity: float = DEFAULT_MIN_SIMILARITY,
    ) -> "EmbeddingIndex | None":
        """Carga embeddings alineados con `song_ids`. Devuelve None si aún no están calculados."""
        with Session(engine) as session:
            rows = dict(
                session.execute(
                    select(SongEmbedding.song_id, SongEmbedding.embedding).where(
                        SongEmbedding.model_name == model_name
                    )
                ).all()
            )
        if not song_ids or any(sid not in rows for sid in song_ids):
            return None
        matrix = np.asarray([rows[sid] for sid in song_ids], dtype=np.float32)
        enc = encoder or SentenceTransformerEncoder(model_name)
        return cls(matrix, song_ids, encoder=enc, model_name=model_name, min_similarity=min_similarity)
