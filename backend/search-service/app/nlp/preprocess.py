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


def document_text(title: str, artist: str, lyrics: str) -> str:
    """Texto que representa a una canción en el modelo vectorial."""
    return f"{title}\n{artist}\n{lyrics}"


class TextPreprocessor:
    LANGUAGES = ("es", "en")

    def __init__(self) -> None:
        self.stopwords = frozenset(
            _strip_accents(w) for lang in ("spanish", "english") for w in stopwords.words(lang)
        )
        # lru_cache: el mismo token siempre da el mismo stem y las letras repiten mucho las palabras
        # (los fragmentos de F4 preprocesan cada línea de 10 letras en cada búsqueda).
        self._stemmers = {"es": lru_cache(maxsize=100_000)(SnowballStemmer("spanish").stem),
                          "en": lru_cache(maxsize=100_000)(PorterStemmer().stem)}

    def tokenize(self, text: str) -> list[str]:
        return [t for t in normalize(text).split() if len(t) > 1 and t not in self.stopwords]

    def document(self, text: str, language: str) -> list[str]:
        stem = self._stemmers[language]
        return [stem(t) for t in self.tokenize(text)]

    def title_terms(self, title: str, language: str) -> list[str]:
        """Título completo (sin quitar stopwords), con el stemmer del idioma de la canción."""
        stem = self._stemmers[language]
        return [stem(t) for t in normalize(title).split()]

    def song_document(self, title: str, artist: str, lyrics: str, language: str) -> list[str]:
        """Términos de una canción: título completo + artista y letra sin stopwords."""
        return self.title_terms(title, language) + self.document(f"{artist}\n{lyrics}", language)

    def _both_stems(self, tokens: list[str]) -> list[str]:
        terms = []
        for token in tokens:
            terms.extend(dict.fromkeys(self._stemmers[lang](token) for lang in self.LANGUAGES))
        return terms

    def query(self, text: str) -> list[str]:
        """Términos de contenido: sin stopwords (si todo eran stopwords, sus palabras sin filtrar)."""
        return self._both_stems(self.tokenize(text) or normalize(text).split())

    def query_all(self, text: str) -> list[str]:
        """Todas las palabras (sin quitar stopwords), igual que se indexa el título."""
        return self._both_stems(normalize(text).split())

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
        }
