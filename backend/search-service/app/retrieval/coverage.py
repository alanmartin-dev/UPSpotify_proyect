"""Cobertura de la consulta: qué fracción de sus palabras aparece en una canción.

Sirve para decidir si una consulta tiene relación con el corpus. El coseno solo no basta: "papas con cuero"
saca 0,075 porque "cuero" sale en una letra y "papa" en otras, y hay búsquedas reales con menos puntaje.
Pero una búsqueda real casi siempre tiene alguna canción del top 10 con TODAS sus palabras (título y artista
100 %, versos 99,7 %, temas 12/12), y una frase sin relación casi nunca (4 de 40). Medición en
docs/relevancia (o el comentario de `SearchService.min_score`).

Cada palabra de la consulta se busca como unigrama en las dos variantes de idioma (`es:pap`, `en:papa`); una
canción está en un idioma, así que la cobertura es la mejor de las dos. Los bigramas no cuentan: son orden,
no palabras.
"""

from app.retrieval.tfidf import TfidfIndex

LANGUAGES = ("es:", "en:")


class TermCoverage:
    def __init__(self, index: TfidfIndex):
        self.index = index
        self._row = {song_id: i for i, song_id in enumerate(index.song_ids)}

    def __call__(self, terms: list[str], song_id: int) -> float:
        """0..1: la mejor fracción, por idioma, de palabras de `terms` presentes en la canción."""
        row = self._row.get(song_id)
        if row is None:
            return 0.0
        present = set(self.index.matrix.indices[self.index.matrix.indptr[row]:self.index.matrix.indptr[row + 1]])
        best = 0.0
        for prefix in LANGUAGES:
            words = {t for t in terms if t.startswith(prefix) and "_" not in t}
            if words:
                hits = sum(1 for t in words if self.index.vocabulary.get(t) in present)
                best = max(best, hits / len(words))
        return best
