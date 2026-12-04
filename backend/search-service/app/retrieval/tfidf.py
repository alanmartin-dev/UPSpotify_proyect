"""F3 — Modelo vectorial TF-IDF propio (fórmulas de scriptexamen.py, vectorizadas).

    tf[d,t]  = veces que aparece el término t en el documento d
    wtf      = 1 + log10(tf)   si tf > 0, si no 0
    df[t]    = nº de documentos con tf > 0
    idf[t]   = log10(N / df[t])          (df ≥ 1: el vocabulario sale del propio corpus)
    w[d,t]   = wtf · idf
    d̂        = w[d] / ‖w[d]‖₂            (documento sin pesos → vector 0)
    coseno(q, d) = q̂ · d̂

Matriz: filas = canciones, columnas = términos (scipy CSR). Artefacto: tfidf.npz + tfidf.json.
"""

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import sparse

FORMULA = "wtf=1+log10(tf); idf=log10(N/df); w=wtf*idf; L2-normalizado; coseno=producto punto"


def _log_tf(counts: np.ndarray) -> np.ndarray:
    return 1 + np.log10(counts)


def _l2_normalize(matrix: sparse.csr_matrix) -> sparse.csr_matrix:
    norms = np.sqrt(matrix.multiply(matrix).sum(axis=1)).A1
    norms[norms == 0] = 1  # documento vacío: queda en 0 (como `norma = 1` del script)
    return sparse.csr_matrix(sparse.diags(1 / norms) @ matrix)


class TfidfIndex:
    def __init__(self, matrix: sparse.csr_matrix, terms: list[str], idf: np.ndarray, df: np.ndarray,
                 song_ids: list[int], meta: dict | None = None):
        self.matrix = matrix
        self.terms = terms
        self.vocabulary = {t: i for i, t in enumerate(terms)}
        self.idf = idf
        self.df = df
        self.song_ids = song_ids
        self.meta = meta or {}

    @classmethod
    def fit(cls, docs: list[list[str]], song_ids: list[int]) -> "TfidfIndex":
        terms = sorted({t for doc in docs for t in doc})
        vocabulary = {t: i for i, t in enumerate(terms)}
        rows, cols, counts = [], [], []
        for row, doc in enumerate(docs):
            for term, count in Counter(doc).items():
                rows.append(row)
                cols.append(vocabulary[term])
                counts.append(count)
        tf = sparse.csr_matrix((np.array(counts, dtype=float), (rows, cols)), shape=(len(docs), len(terms)))

        df = np.bincount(tf.indices, minlength=len(terms))
        idf = np.log10(len(docs) / df)

        weights = tf.copy()
        weights.data = _log_tf(weights.data) * idf[weights.indices]
        weights.eliminate_zeros()  # términos con idf = 0 (están en todos los documentos)
        return cls(_l2_normalize(weights), terms, idf, df, list(song_ids),
                   {"n_docs": len(docs), "n_terms": len(terms), "formula": FORMULA})

    def query_vector(self, terms: list[str]) -> sparse.csr_matrix:
        counts = Counter(t for t in terms if t in self.vocabulary)
        cols = [self.vocabulary[t] for t in counts]
        tf = np.array(list(counts.values()), dtype=float)
        data = _log_tf(tf) * self.idf[cols] if cols else tf
        vec = sparse.csr_matrix((data, ([0] * len(cols), cols)), shape=(1, len(self.terms)))
        return _l2_normalize(vec)

    def scores(self, terms: list[str]) -> np.ndarray:
        """Coseno de la consulta contra cada canción (mismo orden que song_ids)."""
        return np.clip((self.matrix @ self.query_vector(terms).T).toarray().ravel(), 0.0, 1.0)

    def scores_by_language(self, terms: list[str]) -> np.ndarray:
        """Coseno separando términos por prefijo de idioma ('es:', 'en:') para no diluir la norma L2.

        Si los términos no llevan prefijo de idioma, equivale a `scores(terms)`.
        """
        grouped: dict[str, list[str]] = {}
        for t in terms:
            if ":" in t:
                lang, _ = t.split(":", 1)
                grouped.setdefault(lang, []).append(t)
        if len(grouped) <= 1:
            return self.scores(terms)
        combined = np.zeros(len(self.song_ids), dtype=float)
        for lang_terms in grouped.values():
            combined = np.maximum(combined, self.scores(lang_terms))
        return np.clip(combined, 0.0, 1.0)

    def save(self, directory: Path, corpus_sha256: str, name: str = "tfidf") -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        sparse.save_npz(directory / f"{name}.npz", self.matrix, compressed=True)
        meta = {**self.meta, "corpus_sha256": corpus_sha256,
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        payload = {"meta": meta, "terms": self.terms, "idf": self.idf.tolist(), "df": self.df.tolist(),
                   "song_ids": self.song_ids}
        (directory / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False))

    @classmethod
    def load(cls, directory: Path, name: str = "tfidf") -> "TfidfIndex":
        directory = Path(directory)
        payload = json.loads((directory / f"{name}.json").read_text())
        matrix = sparse.load_npz(directory / f"{name}.npz").tocsr()
        return cls(matrix, payload["terms"], np.array(payload["idf"]), np.array(payload["df"]),
                   payload["song_ids"], payload["meta"])
