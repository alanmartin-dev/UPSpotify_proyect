"""Composición en memoria del pipeline del proyecto (F2–F5) para cualquier lista de canciones.

Las mismas clases que `cli.make_tfidf_search_service`, pero sin Postgres ni artefactos en disco:
TextPreprocessor → TfidfIndex (canción completa + título) → TitleBoostedRetriever (α = 0,9)
→ SearchService con SnippetExtractor y TfidfRecommender (mismo género primero).
"""

from app.domain.models import SongRecord
from app.infra.repositories import InMemorySongRepository
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.recommender import TfidfRecommender
from app.retrieval.snippet import SnippetExtractor
from app.retrieval.tfidf import TfidfIndex
from app.retrieval.title_boost import DEFAULT_ALPHA, TitleBoostedRetriever
from app.services.search_service import SearchService


def build_search_service(songs: list[SongRecord], pp: TextPreprocessor, alpha: float = DEFAULT_ALPHA) -> SearchService:
    ids = [s.id for s in songs]
    document = TfidfIndex.fit([pp.song_document(s.title, s.artist, s.lyrics, s.language) for s in songs], ids)
    title = TfidfIndex.fit([pp.title_terms(s.title, s.language) for s in songs], ids)
    repo = InMemorySongRepository(songs)
    return SearchService(TitleBoostedRetriever(document, title, alpha=alpha), pp, repo,
                         SnippetExtractor(pp), model_name=f"tfidf-cosine · título α={alpha}",
                         recommender=TfidfRecommender(document, genres=repo.genres()))
