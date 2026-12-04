"""Modelo híbrido de 3 ramas (implementa el puerto Retriever).

    score(q, d) = clip(
        w_word * coseno_bilingüe(letra 1-2 gramas)
      + w_char * coseno(título + artista, caracteres 3-5 gramas)
      + exact_bonus * 1[frase literal en título/artista/letra],
      0.0, 1.0
    )

Pesos por defecto (diagrama de arquitectura):
- Rama 1 (w_word = 0.75): TF-IDF 1-2 gramas sobre el documento, evaluando cada idioma
  por separado para que los términos 'es:' y 'en:' no diluyan mutuamente la norma L2.
- Rama 2 (w_char = 0.25): TF-IDF de n-gramas de caracteres (3-5) sobre título + artista;
  resuelve búsquedas por banda, typos y caracteres especiales (ej. JAŸ-Z vs Jay Z).
- Rama 3 (exact_bonus = 0.20): bono cuando la consulta normalizada (≥ 2 palabras)
  aparece como sintagma literal en título, artista o letra.
"""

import json
from pathlib import Path

import numpy as np

from app.domain.models import Query
from app.nlp.preprocess import char_ngrams, normalize
from app.retrieval.tfidf import TfidfIndex

DEFAULT_W_WORD = 0.75
DEFAULT_W_CHAR = 0.25
DEFAULT_EXACT_BONUS = 0.20
EXACT_TEXTS_FILE = "exact_texts.json"


def save_exact_texts(directory: Path, song_ids: list[int], texts: list[str], corpus_sha256: str) -> None:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    payload = {"corpus_sha256": corpus_sha256, "song_ids": list(song_ids), "texts": texts}
    (directory / EXACT_TEXTS_FILE).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def load_exact_texts(directory: Path) -> tuple[list[int], list[str]]:
    payload = json.loads((Path(directory) / EXACT_TEXTS_FILE).read_text(encoding="utf-8"))
    return payload["song_ids"], payload["texts"]


class HybridRetriever:
    def __init__(
        self,
        document: TfidfIndex,
        char_title_artist: TfidfIndex,
        exact_texts: list[str] | None = None,
        w_word: float = DEFAULT_W_WORD,
        w_char: float = DEFAULT_W_CHAR,
        exact_bonus: float = DEFAULT_EXACT_BONUS,
    ):
        if list(document.song_ids) != list(char_title_artist.song_ids):
            raise ValueError("los índices de documento y caracteres deben tener las mismas canciones en el mismo orden")
        if exact_texts is not None and len(exact_texts) != len(document.song_ids):
            raise ValueError("exact_texts debe tener el mismo tamaño y orden que song_ids")
        if w_word < 0 or w_char < 0 or exact_bonus < 0:
            raise ValueError("los pesos del modelo híbrido deben ser >= 0")

        self.document = document
        self.char_title_artist = char_title_artist
        self._padded_texts = [f" {normalize(t)} " for t in exact_texts] if exact_texts is not None else None
        self.w_word = w_word
        self.w_char = w_char
        self.exact_bonus = exact_bonus
        self.song_ids = list(document.song_ids)

    def _word_scores(self, query: Query) -> np.ndarray:
        if hasattr(self.document, "scores_by_language"):
            return np.asarray(self.document.scores_by_language(query.terms), dtype=float)
        return np.asarray(self.document.scores(query.terms), dtype=float)

    def _char_scores(self, query: Query) -> np.ndarray:
        grams = char_ngrams(query.text)
        if not grams:
            return np.zeros(len(self.song_ids), dtype=float)
        return np.asarray(self.char_title_artist.scores(grams), dtype=float)

    def _exact_phrase_bonus(self, query: Query) -> np.ndarray:
        zeros = np.zeros(len(self.song_ids), dtype=float)
        if not self._padded_texts or self.exact_bonus == 0:
            return zeros
        phrase = normalize(query.text)
        if len(phrase.split()) < 2:
            return zeros
        needle = f" {phrase} "
        return np.fromiter((self.exact_bonus if needle in text else 0.0 for text in self._padded_texts),
                           dtype=float, count=len(self._padded_texts))

    def scores(self, query: Query) -> np.ndarray:
        word = self._word_scores(query)
        char = self._char_scores(query)
        exact = self._exact_phrase_bonus(query)
        return np.clip(self.w_word * word + self.w_char * char + exact, 0.0, 1.0)
