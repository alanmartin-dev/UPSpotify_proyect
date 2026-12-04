"""F5 — Recomendación: 3 canciones por cada resultado, distintas de las del top y sin repetirse.

Similitud canción–canción = coseno entre sus vectores TF-IDF unitarios (índice de la F3, canción
completa). Asignación voraz en el orden del top: el 1.º resultado elige primero.
Solo coseno > 0 (misma regla que la búsqueda: nunca se muestra algo sin relación).
Con `genres`: primero las del mismo género que la canción (por coseno) y, si no llegan a k, se
completa con las demás (por coseno). El ranking sigue siendo el coseno; el género solo decide en
qué grupo se busca antes (la lista final se muestra por coseno ↓), para que una canción de rap no recomiende EDM por compartir "baby".
"""

import numpy as np

from app.retrieval.tfidf import TfidfIndex


class TfidfRecommender:
    def __init__(
        self,
        index: TfidfIndex,
        genres: dict[int, str] | None = None,
        artists: dict[int, str] | None = None,
        max_per_artist: int | None = None,
        semantic_matrix: np.ndarray | None = None,
        semantic_weight: float = 0.5,
    ):
        self.index = index
        self.genres = genres
        self.artists = artists
        self.max_per_artist = max_per_artist
        self.semantic_matrix = semantic_matrix
        self.semantic_weight = semantic_weight
        self._ids = np.asarray(index.song_ids)
        self._row = {song_id: row for row, song_id in enumerate(index.song_ids)}

    def similar(self, song_id: int) -> np.ndarray:
        """Coseno de la canción con todas las del corpus (combinando TF-IDF y SBERT si existe)."""
        row = self._row[song_id]
        m = self.index.matrix
        lex = np.clip((m @ m.getrow(row).T).toarray().ravel(), 0.0, 1.0)
        if self.semantic_matrix is None or self.semantic_weight == 0:
            return lex
        sem = np.clip((self.semantic_matrix @ self.semantic_matrix[row]).astype(float), 0.0, 1.0)
        return np.clip((1.0 - self.semantic_weight) * lex + self.semantic_weight * sem, 0.0, 1.0)

    def _pick_diverse(self, ranked: list[tuple[int, float]], k: int) -> list[tuple[int, float]]:
        if not self.artists or not self.max_per_artist:
            return ranked[:k]
        picked: list[tuple[int, float]] = []
        overflow: list[tuple[int, float]] = []
        counts: dict[str, int] = {}
        for cand in ranked:
            artist = (self.artists.get(cand[0]) or "").casefold()
            if artist and counts.get(artist, 0) >= self.max_per_artist:
                overflow.append(cand)
                continue
            picked.append(cand)
            if artist:
                counts[artist] = counts.get(artist, 0) + 1
            if len(picked) == k:
                return picked
        return (picked + overflow)[:k]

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
            picks = sorted(self._pick_diverse(ranked, k), key=lambda c: (-c[1], c[0]))  # se muestran por coseno ↓
            used.update(c for c, _ in picks)
            result[song_id] = picks
        return result
