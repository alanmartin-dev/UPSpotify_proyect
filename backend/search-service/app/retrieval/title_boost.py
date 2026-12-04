"""F4 — Más peso al título: score = α·coseno(canción completa) + (1 − α)·coseno(solo título).

Sigue siendo un modelo coseno vectorial (combinación de dos cosenos). α = 0,9 elegido por el
usuario tras medirlo en las 2100 canciones (docs/fases/fase-04-busqueda, experimento de peso del
título): mejora la búsqueda por título sin perjudicar casi la búsqueda por verso (voz, F7).
Canal de título simétrico: el título se indexa sin quitar stopwords (F2), así que recibe
query.full_terms; la canción completa recibe query.terms. Medido: mejora título, título+artista y
verso a la vez (docs/fases/fase-04-busqueda/evidencia/experimento-titulo-sin-stopwords.txt).
Implementa el puerto Retriever, así que SearchService no cambia.
"""

import numpy as np

from app.domain.models import Query
from app.retrieval.tfidf import TfidfIndex

DEFAULT_ALPHA = 0.9


class TitleBoostedRetriever:
    def __init__(self, document: TfidfIndex, title: TfidfIndex, alpha: float = DEFAULT_ALPHA):
        if list(document.song_ids) != list(title.song_ids):
            raise ValueError("los índices de documento y título deben tener las mismas canciones en el mismo orden")
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("alpha debe estar entre 0 y 1")
        self.document, self.title, self.alpha = document, title, alpha
        self.song_ids = list(document.song_ids)

    def scores(self, query: Query) -> np.ndarray:
        document = np.asarray(self.document.scores(query.terms))
        title = np.asarray(self.title.scores(query.full_terms))
        return self.alpha * document + (1 - self.alpha) * title
