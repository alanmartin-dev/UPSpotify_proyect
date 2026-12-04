"""F5 — Recomendación: 3 canciones por cada resultado, distintas de las del top y sin repetirse.

Similitud canción–canción = coseno entre sus vectores TF-IDF unitarios (índice de la F3, canción
completa). Asignación voraz en el orden del top: el 1.º resultado elige primero.
Solo coseno > 0 (misma regla que la búsqueda: nunca se muestra algo sin relación).
"""

import numpy as np

from app.retrieval.tfidf import TfidfIndex


class TfidfRecommender:
    def __init__(self, index: TfidfIndex):
        self.index = index
        self._ids = np.asarray(index.song_ids)
        self._row = {song_id: row for row, song_id in enumerate(index.song_ids)}

    def similar(self, song_id: int) -> np.ndarray:
        """Coseno de la canción con todas las del corpus (orden de song_ids)."""
        m = self.index.matrix
        return np.clip((m @ m.getrow(self._row[song_id]).T).toarray().ravel(), 0.0, 1.0)

    def recommend(self, top_ids: list[int], k: int = 3) -> dict[int, list[tuple[int, float]]]:
        used = set(top_ids)
        result = {}
        for song_id in top_ids:
            scores = self.similar(song_id)
            picks = []
            for i in np.lexsort((self._ids, -scores)):  # coseno ↓, empate por id ↑
                candidate = int(self._ids[i])
                if scores[i] <= 0 or len(picks) == k:
                    break
                if candidate not in used and candidate != song_id:
                    picks.append((candidate, float(scores[i])))
            used.update(c for c, _ in picks)
            result[song_id] = picks
        return result
