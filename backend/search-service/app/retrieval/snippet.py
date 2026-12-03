"""Fragmento de letra (requisito del PDF: "se presente un pequeño fragmento de la canción").

Se elige la línea de la letra ORIGINAL con más términos distintos de la consulta, comparando con el
mismo preprocesamiento de la F2 (sin tildes, stopwords, stemming), y se devuelven de 2 a 4 líneas a
partir de ella. Si ninguna línea coincide, se devuelven las primeras líneas.
"""

from app.nlp.preprocess import TextPreprocessor

LINES = 3  # dentro del rango 2–4 pedido por el plan


class SnippetExtractor:
    def __init__(self, preprocessor: TextPreprocessor, lines: int = LINES):
        self.pp = preprocessor
        self.lines = lines

    def extract(self, lyrics: str, language: str, query_terms: list[str]) -> str:
        lines = [line.strip() for line in lyrics.splitlines() if line.strip()]
        wanted = set(query_terms)
        matches = [len(set(self.pp.document(line, language)) & wanted) for line in lines]
        if not lines or max(matches) == 0:
            return "\n".join(lines[: self.lines])
        best = matches.index(max(matches))
        window = lines[best: best + self.lines]
        if len(window) < 2:  # la mejor línea es la última: se incluye la anterior
            window = lines[max(0, best - 1): best + 1]
        return "\n".join(window)
