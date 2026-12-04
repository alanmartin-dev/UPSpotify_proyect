"""Tabla songs → índices TF-IDF en models/:
    tfidf.{npz,json}        canción completa (clean_text: título + artista + letra)
    tfidf_title.{npz,json}  solo el título (para TitleBoostedRetriever, F4)
Ambos con las mismas filas (song_ids) en el mismo orden.
"""

import hashlib
from pathlib import Path

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.infra.orm import Song
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.tfidf import TfidfIndex


def build_index(engine: Engine, out_dir: Path) -> dict:
    with Session(engine) as session:
        rows = session.execute(
            select(Song.id, Song.clean_text, Song.title, Song.language)
            .where(Song.clean_text.is_not(None)).order_by(Song.id)
        ).all()
        pending = session.scalar(select(func.count()).select_from(Song).where(Song.clean_text.is_(None)))

    corpus_sha256 = hashlib.sha256("\n".join(f"{r.id}\t{r.clean_text}" for r in rows).encode()).hexdigest()
    ids = [r.id for r in rows]
    index = TfidfIndex.fit([r.clean_text.split() for r in rows], ids)
    index.save(out_dir, corpus_sha256=corpus_sha256)
    pp = TextPreprocessor()
    titles = TfidfIndex.fit([pp.title_terms(r.title, r.language) for r in rows], ids)
    titles.save(out_dir, corpus_sha256=corpus_sha256, name="tfidf_title")
    return {
        "n_docs": len(rows),
        "n_terms": len(index.terms),
        "nnz": int(index.matrix.nnz),
        "density": index.matrix.nnz / max(1, len(rows) * len(index.terms)),
        "pending_preprocess": pending,
        "corpus_sha256": corpus_sha256,
    }
