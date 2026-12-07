"""F4 — Caso de uso de búsqueda: consulta → top k canciones por coseno + fragmento de letra.

Depende solo de puertos (Retriever, Preprocessor, SongRepository): sirve igual para TF-IDF (F3)
y para embeddings (F8).
"""

import time
from collections.abc import Callable

import numpy as np

from app.domain.models import Query, RankedSong, RelatedSong, SearchResult
from app.domain.ports import Preprocessor, Recommender, Retriever, SongRepository
from app.retrieval.snippet import SnippetExtractor


def top_k(song_ids: list[int], scores: np.ndarray, k: int) -> list[tuple[int, float]]:
    """Hasta k canciones con score > 0, por score descendente; empates por id ascendente.

    Score 0 = la canción no comparte ninguna palabra con la consulta: nunca se devuelve
    (antes se rellenaba hasta k con las de id más bajo, sin relación).
    """
    ids = np.asarray(song_ids)
    order = [i for i in np.lexsort((ids, -scores)) if scores[i] > 0][:k]
    return [(int(ids[i]), float(scores[i])) for i in order]


ALL_GENRES = "all"


class SearchService:
    def __init__(self, retriever: Retriever, preprocessor: Preprocessor, songs: SongRepository,
                 snippets: SnippetExtractor, model_name: str, recommender: Recommender | None = None,
                 related_k: int = 3, coverage: Callable[[list[str], int], float] | None = None,
                 min_score: float = 0.0):
        self.recommender = recommender
        # Relevancia (solo TF-IDF; con embeddings ningún umbral separa ruido de consultas reales, F8).
        # Si ninguna canción del top tiene TODAS las palabras de la consulta, la búsqueda es dudosa:
        # - mejor puntaje < min_score → sin resultados ("papas con cuero": cubre 1 de 2 palabras, 0,075)
        # - si no → resultados marcados como coincidencia débil.
        # Medido en el corpus de 2100 con min_score = 0,12: bloquea 34 de 40 frases sin relación; títulos,
        # artistas y 12 búsquedas por tema intactos; de 1480 búsquedas reales 1,7 % quedan sin resultados
        # (casi todas pares de palabras cortados al azar de un verso) y 1,5 % como débiles.
        self.coverage = coverage
        self.min_score = min_score
        self.related_k = related_k
        self.retriever = retriever
        self.preprocessor = preprocessor
        self.songs = songs
        self.snippets = snippets
        self.model_name = model_name
        self._genres: np.ndarray | None = None  # género alineado con retriever.song_ids (se lee una vez)

    def genre_mask(self, genre: str) -> np.ndarray:
        """True en las canciones del género pedido. Género desconocido → ValueError con los válidos."""
        if self._genres is None:
            by_id = self.songs.genres()
            self._genres = np.array([by_id.get(i, "") for i in self.retriever.song_ids])
        valid = sorted(set(self._genres) - {""})
        if genre not in valid:
            raise ValueError(f"género desconocido {genre!r}; válidos: {', '.join(valid)}")
        return self._genres == genre

    def build_query(self, text: str) -> Query:
        return Query(text=text, terms=self.preprocessor.query(text), full_terms=self.preprocessor.query_all(text))

    def search(self, query: str, k: int = 10, genre: str | None = None, related_k: int | None = None) -> SearchResult:
        """Top k por coseno. Con `genre`, solo compiten las canciones de ese género (filtro, no re-ranking).
        `genre="all"` equivale a no filtrar (valor del selector del front)."""
        start = time.perf_counter()
        q = self.build_query(query)
        terms = q.terms
        scores = np.clip(np.asarray(self.retriever.scores(q), dtype=float), 0.0, 1.0)
        if genre and genre != ALL_GENRES:
            scores = np.where(self.genre_mask(genre), scores, 0.0)
        ranked = top_k(self.retriever.song_ids, scores, k)
        if not ranked:
            return SearchResult(query=query, terms=terms, results=[], model=self.model_name,
                                took_ms=(time.perf_counter() - start) * 1000,
                                candidates=len(self.retriever.song_ids), no_match=True)
        weak = False
        if self.coverage is not None and max(self.coverage(terms, song_id) for song_id, _ in ranked) < 1.0:
            if ranked[0][1] < self.min_score:
                return SearchResult(query=query, terms=terms, results=[], model=self.model_name,
                                    took_ms=(time.perf_counter() - start) * 1000,
                                    candidates=len(self.retriever.song_ids), no_match=True)
            weak = True
        top_ids = [song_id for song_id, _ in ranked]
        n_related = self.related_k if related_k is None else related_k
        recs = self.recommender.recommend(top_ids, k=n_related) if self.recommender and n_related else {}
        rec_ids = [i for items in recs.values() for i, _ in items]
        songs = self.songs.get_many(top_ids + rec_ids)  # una sola lectura: top + recomendaciones
        results = [
            RankedSong(song=songs[song_id], score=score,
                       snippet=self.snippets.extract(songs[song_id].lyrics, songs[song_id].language, terms))
            for song_id, score in ranked
        ]
        related = {song_id: [RelatedSong(song=songs[i], score=score) for i, score in items]
                   for song_id, items in recs.items()}
        return SearchResult(query=query, terms=terms, results=results, model=self.model_name,
                            took_ms=(time.perf_counter() - start) * 1000, candidates=len(self.retriever.song_ids),
                            related=related, weak_match=weak)
