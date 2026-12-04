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

def build_dual_index_and_clusters(engine: Engine, out_dir: Path, n_clusters: int = 9, title_boost: int = 2) -> dict:
    """Construye índice de búsqueda (con artista + bigramas), índice de recomendación (sin artista) y K-Means."""
    from app.nlp.preprocess import TextPreprocessor
    from app.retrieval.kmeans import LyricsClusterModel

    pp = TextPreprocessor()
    with Session(engine) as session:
        songs = session.scalars(select(Song).order_by(Song.id)).all()

    song_ids = [s.id for s in songs]
    search_docs, rec_docs = [], []

    for s in songs:
        lang = s.language or "en"
        # 1) Documento de Búsqueda: repite título `title_boost` veces para darle mayor peso + artista + letra + bigramas
        base_stems = pp.song_document(s.title, s.artist, s.lyrics, lang)
        title_stems = [pp._stemmers.get(lang, pp._stemmers["en"])(t) for t in pp.tokenize(s.title)]
        search_docs.append(pp.add_bigrams(title_stems * (title_boost - 1) + base_stems))

        # 2) Documento de Recomendación: SOLO título + letra (SIN artista) + bigramas
        rec_docs.append(pp.lyrics_recommendation_doc(s.title, s.lyrics, lang))

    out_dir = Path(out_dir)
    corpus_hash = hashlib.sha256("\n".join(f"{s.id}:{s.content_hash}" for s in songs).encode()).hexdigest()

    search_idx = TfidfIndex.fit(search_docs, song_ids)
    search_idx.save(out_dir / "search_tfidf", corpus_sha256=corpus_hash)

    rec_idx = TfidfIndex.fit(rec_docs, song_ids)
    rec_idx.save(out_dir / "rec_tfidf", corpus_sha256=corpus_hash)

    clusters = LyricsClusterModel.fit(rec_idx.matrix, song_ids, n_clusters=n_clusters)
    clusters.save(out_dir / "kmeans")

    return {
        "n_docs": len(song_ids),
        "search_terms": len(search_idx.terms),
        "rec_terms": len(rec_idx.terms),
        "n_clusters": n_clusters,
        "silhouette_cosine": clusters.meta["silhouette_cosine"],
    }