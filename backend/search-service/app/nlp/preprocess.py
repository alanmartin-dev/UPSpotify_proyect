"""F2 — Preprocesamiento NLP (pipeline de scriptexamen.py, corregido).

Una sola implementación para corpus y consultas:
    minúsculas → quitar [Chorus]/[Verse] → quitar tildes y ñ → quitar puntuación
    → tokenizar → quitar stopwords es ∪ en y tokens de 1 carácter → stemming

- Documento (canción): stemmer del idioma de la canción (Snowball español / Porter inglés).
- Consulta: el idioma de un texto corto no es fiable → cada token se stemiza con AMBOS
  stemmers y se conservan las dos formas, así la consulta alcanza documentos de los dos idiomas.
- Título: se indexa COMPLETO (sin quitar stopwords). Hay títulos hechos solo de stopwords
  ("Only You", "Tú", "Nada", "Sintiendo": 46 de 2100) que si no serían imposibles de buscar.
  Si una consulta queda vacía tras quitar stopwords, se usan sus palabras sin filtrar.
- Prefijo de idioma: cada término es "<idioma>:<stem>". Snowball("partio") y Porter("party") dan
  los dos "parti"; sin prefijo, "corazon partio" encontraba canciones de fiestas en inglés.
- Bigramas: además de cada stem, el par de stems contiguos de la MISMA línea ("es:music_liger"),
  para que una frase pese más que sus palabras sueltas. Nunca cruzan un salto de línea.
- Canciones bilingües: cada término usa el idioma de la CANCIÓN, no el de su línea. Medido (346
  versos en el otro idioma de su canción): detectar el idioma por línea bajó top 1 de 0,908 a 0,832,
  porque "en:corazon" es raro (idf alto) y "es:corazon" no. La consulta ya prueba los dos idiomas.
"""

import re
import unicodedata
from functools import lru_cache

from nltk.corpus import stopwords
from nltk.stem import PorterStemmer, SnowballStemmer

_TAGS = re.compile(r"\[[^\]]*\]")          # [Chorus], [Verse 1: Eminem]
_NON_ALNUM = re.compile(r"[^a-z0-9]+")     # tras quitar tildes, todo lo demás es separador


def _strip_accents(text: str) -> str:
    """'corazón niño' → 'corazon nino' (igual que sin_tildes del script original)."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalize(text: str) -> str:
    text = _TAGS.sub(" ", text.lower())
    text = _NON_ALNUM.sub(" ", _strip_accents(text))
    return text.strip()


def char_ngrams(text: str, min_n: int = 3, max_n: int = 5) -> list[str]:
    """N-gramas de caracteres (3-5) por palabra (estilo char_wb), tolerantes a typos y símbolos."""
    norm = normalize(text)
    if not norm:
        return []
    grams: list[str] = []
    for token in norm.split():
        padded = f" {token} "
        length = len(padded)
        for n in range(min_n, max_n + 1):
            if length >= n:
                grams.extend(padded[i : i + n] for i in range(length - n + 1))
    return grams


def document_text(title: str, artist: str, lyrics: str) -> str:
    """Texto que representa a una canción en el modelo vectorial."""
    return f"{title}\n{artist}\n{lyrics}"


class TextPreprocessor:
    LANGUAGES = ("es", "en")

    def __init__(self, bigrams: bool = True) -> None:
        self.bigrams = bigrams
        self.stopwords = frozenset(
            _strip_accents(w) for lang in ("spanish", "english") for w in stopwords.words(lang)
        )
        # lru_cache: el mismo token siempre da el mismo stem y las letras repiten mucho las palabras
        # (los fragmentos de F4 preprocesan cada línea de 10 letras en cada búsqueda).
        self._stemmers = {"es": lru_cache(maxsize=100_000)(SnowballStemmer("spanish").stem),
                          "en": lru_cache(maxsize=100_000)(PorterStemmer().stem)}

    def tokenize(self, text: str) -> list[str]:
        return [t for t in normalize(text).split() if len(t) > 1 and t not in self.stopwords]

    def _terms(self, tokens: list[str], language: str, bigrams: bool | None) -> list[str]:
        """Stems con prefijo de idioma + (opcional) bigramas de stems contiguos. `tokens` = una línea."""
        stem = self._stemmers[language]
        stems = [f"{language}:{stem(t)}" for t in tokens]
        if not (self.bigrams if bigrams is None else bigrams):
            return stems
        return stems + [f"{a}_{b.split(':', 1)[1]}" for a, b in zip(stems, stems[1:])]

    def document(self, text: str, language: str, bigrams: bool | None = None) -> list[str]:
        """Términos sin stopwords, línea por línea (los bigramas no cruzan saltos de línea)."""
        terms = []
        for line in text.splitlines():
            terms.extend(self._terms(self.tokenize(line), language, bigrams))
        return terms

    def title_terms(self, title: str, language: str) -> list[str]:
        """Título completo (sin quitar stopwords), con el stemmer del idioma de la canción."""
        return self._terms(normalize(title).split(), language, None)

    def song_document(self, title: str, artist: str, lyrics: str, language: str) -> list[str]:
        """Términos de una canción: título completo + artista y letra sin stopwords."""
        return self.title_terms(title, language) + self.document(f"{artist}\n{lyrics}", language)

    def _both_languages(self, tokens: list[str], bigrams: bool | None) -> list[str]:
        """El idioma de una consulta corta no es fiable: términos con cada stemmer, cada uno con su prefijo."""
        return [t for lang in self.LANGUAGES for t in self._terms(tokens, lang, bigrams)]

    def query(self, text: str, bigrams: bool | None = None) -> list[str]:
        """Términos de contenido: sin stopwords (si todo eran stopwords, sus palabras sin filtrar)."""
        return self._both_languages(self.tokenize(text) or normalize(text).split(), bigrams)

    def query_all(self, text: str, bigrams: bool | None = None) -> list[str]:
        """Todas las palabras (sin quitar stopwords), igual que se indexa el título."""
        return self._both_languages(normalize(text).split(), bigrams)

    def steps(self, text: str, language: str) -> dict[str, object]:
        """Salida de cada etapa, para documentar y explicar el pipeline."""
        normalized = normalize(text)
        tokens = normalized.split()
        kept = [t for t in tokens if len(t) > 1 and t not in self.stopwords]
        return {
            "original": text,
            "normalizado": normalized,
            "tokens": tokens,
            "sin_stopwords": kept,
            "stemming": [self._stemmers[language](t) for t in kept],
            "terminos": self._terms(kept, language, None),
        }
