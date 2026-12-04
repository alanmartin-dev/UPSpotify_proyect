"""Tabla songs → índices TF-IDF en models/:
    tfidf.{npz,json}        canción completa (clean_text: título + artista + letra, 1-2 gramas)
    tfidf_title.{npz,json}  solo el título (para TitleBoostedRetriever, F4)
    tfidf_char.{npz,json}   caracteres 3-5 gramas de título + artista (para HybridRetriever)
    exact_texts.json        texto normalizado para bono de frase exacta (para HybridRetriever)
Todos con las mismas filas (song_ids) en el mismo orden.
"""

import hashlib
from pathlib import Path

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.infra.orm import Song
from app.nlp.preprocess import TextPreprocessor, char_ngrams, normalize
from app.retrieval.hybrid import save_exact_texts
from app.retrieval.tfidf import TfidfIndex


def build_index(engine: Engine, out_dir: Path) -> dict:
    with Session(engine) as session:
        rows = session.execute(
            select(Song.id, Song.clean_text, Song.title, Song.artist, Song.lyrics, Song.language)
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
    chars = TfidfIndex.fit([char_ngrams(f"{r.title} {r.artist}") for r in rows], ids)
    chars.save(out_dir, corpus_sha256=corpus_sha256, name="tfidf_char")
    exact = [normalize(f"{r.title} {r.artist} {r.lyrics}") for r in rows]
    save_exact_texts(out_dir, ids, exact, corpus_sha256=corpus_sha256)
    return {
        "n_docs": len(rows),
        "n_terms": len(index.terms),
        "n_char_terms": len(chars.terms),
        "nnz": int(index.matrix.nnz),
        "density": index.matrix.nnz / max(1, len(rows) * len(index.terms)),
        "pending_preprocess": pending,
        "corpus_sha256": corpus_sha256,
    }
