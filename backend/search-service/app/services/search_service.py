"""F4 — Caso de uso de búsqueda: consulta → top k canciones por coseno + fragmento de letra.

Depende solo de puertos (Retriever, Preprocessor, SongRepository): sirve igual para TF-IDF (F3)
y para embeddings (F8).
"""

import time

import numpy as np

from app.domain.models import Query, RankedSong, RelatedSong, SearchResult
from app.domain.ports import Preprocessor, Recommender, Retriever, SongRepository
from app.nlp.preprocess import normalize
from app.retrieval.snippet import SnippetExtractor


GENRE_ALIASES: dict[str, tuple[str, ...]] = {
    "rock": ("rock", "rockero", "rockera"),
    "hiphop": ("hiphop", "hip hop", "rap", "trap"),
    "electronic": ("electronic", "electronica", "edm", "techno", "tecno", "house"),
}


def detect_genre_intent(query: str, valid_genres: set[str]) -> str | None:
    """Detecta si la consulta pide explícitamente un género del corpus (ej. 'rock', 'hip hop')."""
    padded = f" {normalize(query)} "
    matches = [
        genre
        for genre, aliases in GENRE_ALIASES.items()
        if genre in valid_genres and any(f" {alias} " in padded for alias in aliases)
    ]
    return matches[0] if len(matches) == 1 else None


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
                 related_k: int = 3, auto_genre: bool = True):
        self.recommender = recommender
        self.related_k = related_k
        self.retriever = retriever
        self.preprocessor = preprocessor
        self.songs = songs
        self.snippets = snippets
        self.model_name = model_name
        self.auto_genre = auto_genre
        self._genres: np.ndarray | None = None  # género alineado con retriever.song_ids (se lee una vez)

    def _ensure_genres(self) -> set[str]:
        if self._genres is None:
            by_id = self.songs.genres()
            self._genres = np.array([by_id.get(i, "") for i in self.retriever.song_ids])
        return set(self._genres) - {""}

    def genre_mask(self, genre: str) -> np.ndarray:
        """True en las canciones del género pedido. Género desconocido → ValueError con los válidos."""
        valid = sorted(self._ensure_genres())
        if genre not in valid:
            raise ValueError(f"género desconocido {genre!r}; válidos: {', '.join(valid)}")
        return self._genres == genre

    def build_query(self, text: str) -> Query:
        return Query(text=text, terms=self.preprocessor.query(text), full_terms=self.preprocessor.query_all(text))

    def search(self, query: str, k: int = 10, genre: str | None = None, related_k: int | None = None) -> SearchResult:
        """Top k por coseno. Con `genre`, solo compiten las canciones de ese género (filtro, no re-ranking).
        `genre="all"` equivale a no filtrar (valor del selector del front).
        Si `genre` es None y `auto_genre=True`, detecta intención explícita de género en la consulta."""
        start = time.perf_counter()
        q = self.build_query(query)
        terms = q.terms
        scores = np.clip(np.asarray(self.retriever.scores(q), dtype=float), 0.0, 1.0)
        effective_genre = genre
        if effective_genre is None and self.auto_genre and detect_genre_intent(query, set(GENRE_ALIASES)):
            effective_genre = detect_genre_intent(query, self._ensure_genres())
        if effective_genre and effective_genre != ALL_GENRES:
            scores = np.where(self.genre_mask(effective_genre), scores, 0.0)
        ranked = top_k(self.retriever.song_ids, scores, k)
        if not ranked:
            return SearchResult(query=query, terms=terms, results=[], model=self.model_name,
                                took_ms=(time.perf_counter() - start) * 1000,
                                candidates=len(self.retriever.song_ids), no_match=True)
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
                            related=related)
