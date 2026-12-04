"""F5 — Recomendación: 3 canciones por cada resultado, distintas de las del top y sin repetirse.

Similitud canción–canción = coseno entre sus vectores TF-IDF unitarios (índice de la F3, canción
completa). Asignación voraz en el orden del top: el 1.º resultado elige primero.
Solo coseno > 0 (misma regla que la búsqueda: nunca se muestra algo sin relación).
Con `genres`: primero las del mismo género que la canción (por coseno) y, si no llegan a k, se
completa con las demás (por coseno). El ranking sigue siendo el coseno; el género solo decide en
qué grupo se busca antes (la lista final se muestra por coseno ↓), para que una canción de rap no recomiende EDM por compartir "baby".
"""

import numpy as np



class TfidfRecommender:
    def __init__(self, index, genres: dict[int, str] | None = None):  # TfidfIndex o EmbeddingIndex
        self.index = index
        self.genres = genres
        self._ids = np.asarray(index.song_ids)
        self._row = {song_id: row for row, song_id in enumerate(index.song_ids)}

    def similar(self, song_id: int) -> np.ndarray:
        """Coseno de la canción con todas las del corpus (orden de song_ids).
        Sirve igual para la matriz TF-IDF (dispersa) y para la de embeddings (densa, F8)."""
        m, row = self.index.matrix, self._row[song_id]
        if isinstance(m, np.ndarray):
            return np.clip(m @ m[row], 0.0, 1.0).astype(float)
        return np.clip((m @ m.getrow(row).T).toarray().ravel(), 0.0, 1.0)

    def recommend(self, top_ids: list[int], k: int = 3) -> dict[int, list[tuple[int, float]]]:
        used = set(top_ids)
        result = {}
        for song_id in top_ids:
            scores = self.similar(song_id)
            ranked = [(int(self._ids[i]), float(scores[i]))  # coseno ↓, empate por id ↑
                      for i in np.lexsort((self._ids, -scores)) if scores[i] > 0]
            ranked = [(c, s) for c, s in ranked if c not in used and c != song_id]
            if self.genres:
                genre = self.genres.get(song_id)
                ranked = ([c for c in ranked if self.genres.get(c[0]) == genre]
                          + [c for c in ranked if self.genres.get(c[0]) != genre])
            picks = sorted(ranked[:k], key=lambda c: (-c[1], c[0]))  # se muestran por coseno ↓
            used.update(c for c, _ in picks)
            result[song_id] = picks
        return result
