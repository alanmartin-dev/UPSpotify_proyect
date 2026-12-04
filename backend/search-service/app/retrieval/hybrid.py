"""Modelo híbrido de 3 o 4 ramas (implementa el puerto Retriever).

Sin embeddings (3 ramas léxicas del diagrama):
    score(q, d) = clip(
        0.75 * coseno_bilingüe(letra 1-2 gramas)
      + 0.25 * coseno(título + artista, caracteres 3-5 gramas)
      + 0.20 * 1[frase literal en título/artista/letra],
      0.0, 1.0
    )

Con embeddings SBERT (4 ramas — ensemble léxico + semántico):
    score(q, d) = clip(
        0.50 * coseno_bilingüe(letra 1-2 gramas)
      + 0.20 * coseno(título + artista, caracteres 3-5 gramas)
      + 0.30 * coseno_semántico(SBERT, con umbral anti-ruido)
      + 0.20 * 1[frase literal en título/artista/letra],
      0.0, 1.0
    )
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

DEFAULT_SEMANTIC_W_WORD = 0.50
DEFAULT_SEMANTIC_W_CHAR = 0.20
DEFAULT_W_SEMANTIC = 0.30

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
        semantic=None,
        w_word: float | None = None,
        w_char: float | None = None,
        w_semantic: float | None = None,
        exact_bonus: float = DEFAULT_EXACT_BONUS,
    ):
        if list(document.song_ids) != list(char_title_artist.song_ids):
            raise ValueError("los índices de documento y caracteres deben tener las mismas canciones en el mismo orden")
        if exact_texts is not None and len(exact_texts) != len(document.song_ids):
            raise ValueError("exact_texts debe tener el mismo tamaño y orden que song_ids")
        if semantic is not None and list(semantic.song_ids) != list(document.song_ids):
            raise ValueError("el índice semántico debe tener las mismas canciones en el mismo orden")

        has_sem = semantic is not None
        self.w_word = (DEFAULT_SEMANTIC_W_WORD if has_sem else DEFAULT_W_WORD) if w_word is None else w_word
        self.w_char = (DEFAULT_SEMANTIC_W_CHAR if has_sem else DEFAULT_W_CHAR) if w_char is None else w_char
        self.w_semantic = (DEFAULT_W_SEMANTIC if has_sem else 0.0) if w_semantic is None else w_semantic
        self.exact_bonus = exact_bonus
        if self.w_word < 0 or self.w_char < 0 or self.w_semantic < 0 or self.exact_bonus < 0:
            raise ValueError("los pesos del modelo híbrido deben ser >= 0")

        self.document = document
        self.char_title_artist = char_title_artist
        self.semantic = semantic
        self._padded_texts = [f" {normalize(t)} " for t in exact_texts] if exact_texts is not None else None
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

    def _semantic_scores(self, query: Query) -> np.ndarray:
        if self.semantic is None or self.w_semantic == 0:
            return np.zeros(len(self.song_ids), dtype=float)
        return np.asarray(self.semantic.scores(query.text), dtype=float)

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
        sem = self._semantic_scores(query)
        exact = self._exact_phrase_bonus(query)
        return np.clip(self.w_word * word + self.w_char * char + self.w_semantic * sem + exact, 0.0, 1.0)
