"""F8 — Índice denso y retriever por coseno con embeddings.

Cada canción es un vector unitario (título + artista + letra, codificado por el LLM de embeddings) y, además,
un vector por estrofa: un verso de 6 palabras se diluye en el vector de una letra de ~350 palabras. El score de
una canción es máx(coseno con la canción, coseno con su mejor estrofa) (experimento embed-fragmentos: verso
R@1 0.26 → 0.64, título 0.86 → 0.82). Coseno = producto punto, igual que en la F3; `min_score` corta lo que no tiene relación (los embeddings
nunca dan 0, así que sin umbral toda consulta devolvería 10 canciones).
"""

import re

import numpy as np

from app.domain.models import Query, SongRecord


def embedding_text(song: SongRecord) -> str:
    """Documento que se codifica: título, artista y letra completa (Qwen3 lee hasta 32 k tokens)."""
    return f"{song.title}\n{song.artist}\n{song.lyrics}"


def chunks_of(lyrics: str, max_lines: int = 8) -> list[str]:
    """Estrofas (separadas por línea en blanco); las de más de `max_lines` líneas se parten en bloques."""
    out = []
    for block in re.split(r"\n\s*\n", lyrics.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        out += ["\n".join(lines[i:i + max_lines]) for i in range(0, len(lines), max_lines)]
    return out


def l2_normalize(matrix: np.ndarray) -> np.ndarray:
    m = np.atleast_2d(np.asarray(matrix, dtype=np.float32))
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms


class EmbeddingIndex:
    """N × D, filas unitarias, alineadas con song_ids (mismo papel que TfidfIndex).

    `chunks` (M × D, opcional): un vector por estrofa; `chunk_song_ids[j]` es la canción de la estrofa j.
    `matrix` sigue siendo el vector de la canción entera (lo usa también la recomendación canción–canción)."""

    def __init__(self, matrix: np.ndarray, song_ids: list[int], model_name: str,
                 chunks: np.ndarray | None = None, chunk_song_ids: list[int] | None = None):
        self.matrix = l2_normalize(matrix)
        self.song_ids = list(song_ids)
        self.model_name = model_name
        if self.matrix.shape[0] != len(self.song_ids):
            raise ValueError("matrix y song_ids deben tener el mismo número de canciones")
        self.chunks, self.chunk_rows = None, None
        if chunks is not None and len(chunks):
            row = {sid: i for i, sid in enumerate(self.song_ids)}
            if len(chunks) != len(chunk_song_ids) or any(sid not in row for sid in chunk_song_ids):
                raise ValueError("cada estrofa debe pertenecer a una canción del índice")
            self.chunks = l2_normalize(chunks)
            self.chunk_rows = np.asarray([row[sid] for sid in chunk_song_ids])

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
        if self.index.chunks is not None:  # por canción, el mejor entre ella y sus estrofas
            np.maximum.at(scores, self.index.chunk_rows, np.clip(self.index.chunks @ q, 0.0, 1.0))
        return np.where(scores >= self.min_score, scores, 0.0) if self.min_score > 0 else scores
