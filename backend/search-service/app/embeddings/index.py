"""F8 — Índice denso y retriever por coseno con embeddings.

Cada canción es un vector unitario (título + artista + letra, codificado por el LLM de embeddings).
Coseno = producto punto, igual que en la F3; `min_score` corta lo que no tiene relación (los embeddings
nunca dan 0, así que sin umbral toda consulta devolvería 10 canciones).
"""

import numpy as np

from app.domain.models import Query, SongRecord


def embedding_text(song: SongRecord) -> str:
    """Documento que se codifica: título, artista y letra completa (Qwen3 lee hasta 32 k tokens)."""
    return f"{song.title}\n{song.artist}\n{song.lyrics}"


def l2_normalize(matrix: np.ndarray) -> np.ndarray:
    m = np.atleast_2d(np.asarray(matrix, dtype=np.float32))
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms


class EmbeddingIndex:
    """N × D, filas unitarias, alineadas con song_ids (mismo papel que TfidfIndex)."""

    def __init__(self, matrix: np.ndarray, song_ids: list[int], model_name: str):
        self.matrix = l2_normalize(matrix)
        self.song_ids = list(song_ids)
        self.model_name = model_name
        if self.matrix.shape[0] != len(self.song_ids):
            raise ValueError("matrix y song_ids deben tener el mismo número de canciones")

    @property
    def dim(self) -> int:
        return int(self.matrix.shape[1])


class EmbeddingRetriever:
    """Puerto Retriever: coseno entre el vector de la consulta y el de cada canción."""

    def __init__(self, index: EmbeddingIndex, embedder, min_score: float = 0.0):
        self.index, self.embedder, self.min_score = index, embedder, min_score
        self.song_ids = index.song_ids

    def scores(self, query: Query) -> np.ndarray:
        q = l2_normalize(self.embedder.encode_query(query.text))[0]
        scores = np.clip(self.index.matrix @ q, 0.0, 1.0).astype(float)
        return np.where(scores >= self.min_score, scores, 0.0) if self.min_score > 0 else scores
