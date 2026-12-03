"""Tabla songs (clean_text) → índice TF-IDF guardado en models/ (tfidf.npz + tfidf.json)."""

import hashlib
from pathlib import Path

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.infra.orm import Song
from app.retrieval.tfidf import TfidfIndex


def build_index(engine: Engine, out_dir: Path) -> dict:
    with Session(engine) as session:
        rows = session.execute(
            select(Song.id, Song.clean_text).where(Song.clean_text.is_not(None)).order_by(Song.id)
        ).all()
        pending = session.scalar(select(func.count()).select_from(Song).where(Song.clean_text.is_(None)))

    corpus_sha256 = hashlib.sha256("\n".join(f"{i}\t{c}" for i, c in rows).encode()).hexdigest()
    index = TfidfIndex.fit([clean.split() for _, clean in rows], [song_id for song_id, _ in rows])
    index.save(out_dir, corpus_sha256=corpus_sha256)
    return {
        "n_docs": len(rows),
        "n_terms": len(index.terms),
        "nnz": int(index.matrix.nnz),
        "density": index.matrix.nnz / max(1, len(rows) * len(index.terms)),
        "pending_preprocess": pending,
        "corpus_sha256": corpus_sha256,
    }
