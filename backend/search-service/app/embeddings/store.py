"""F8 — Vectores en pgvector (tabla song_embeddings): cálculo incremental y búsqueda exacta.

- Un vector por (canción, modelo). Se recalcula solo si cambió el `content_hash` de la canción.
- Se guarda por lotes: si el cálculo (≈ 80 min en CPU con Qwen3) se corta, se retoma donde quedó.
- `pgvector_top` es la búsqueda exacta `ORDER BY embedding <=> q` (sin índice HNSW); la API usa la misma
  matriz cargada en memoria, que da el mismo orden (probado en tests/test_embedding_store.py).
"""

import time
from pathlib import Path

import numpy as np
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.domain.models import SongRecord
from app.embeddings.index import EmbeddingIndex, embedding_text, l2_normalize
from app.infra.orm import Song, SongEmbedding


def build_embeddings(engine: Engine, embedder, batch_size: int = 8, log=None) -> dict:
    with Session(engine) as s:
        songs = s.execute(select(Song.id, Song.title, Song.artist, Song.lyrics, Song.content_hash)
                          .order_by(Song.id)).all()
        done = dict(s.execute(select(SongEmbedding.song_id, SongEmbedding.content_hash)
                              .where(SongEmbedding.model_name == embedder.model_name)).all())
    pending = [x for x in songs if done.get(x.id) != x.content_hash]
    start = time.perf_counter()
    for i in range(0, len(pending), batch_size):
        batch = pending[i:i + batch_size]
        texts = [embedding_text(SongRecord(id=x.id, title=x.title, artist=x.artist, album=None, genre="",
                                           year=None, duration_ms=None, cover_url=None, preview_url=None,
                                           external_url=None, lyrics=x.lyrics, language=""))
                 for x in batch]
        vectors = l2_normalize(embedder.encode_documents(texts, batch_size=batch_size))
        with Session(engine) as s, s.begin():
            for x, v in zip(batch, vectors):
                s.merge(SongEmbedding(song_id=x.id, model_name=embedder.model_name, embedding=v.tolist(),
                                      content_hash=x.content_hash))
        if log:
            n = i + len(batch)
            eta = (time.perf_counter() - start) / n * (len(pending) - n)
            log(f"  {n}/{len(pending)} · {(time.perf_counter() - start) / n:.2f} s/canción · faltan ≈ {eta / 60:.1f} min")
    return {"model": embedder.model_name, "total": len(songs), "computed": len(pending),
            "skipped": len(songs) - len(pending)}


def load_index(engine: Engine, model_name: str) -> EmbeddingIndex:
    with Session(engine) as s:
        ids = list(s.scalars(select(Song.id).order_by(Song.id)))
        rows = dict(s.execute(select(SongEmbedding.song_id, SongEmbedding.embedding)
                              .where(SongEmbedding.model_name == model_name)).all())
    missing = [i for i in ids if i not in rows]
    if not ids or missing:
        raise LookupError(f"faltan {len(missing) or 'todos los'} vectores de {model_name!r}: "
                          f"ejecuta python -m app.cli embed")
    return EmbeddingIndex(np.asarray([rows[i] for i in ids], dtype=np.float32), ids, model_name)


def export_embeddings(engine: Engine, model_name: str, path: Path, revision: str) -> int:
    """Vectores de `model_name` → .npz en float16 (la mitad de peso; error de coseno ~1e-4), por content_hash."""
    with Session(engine) as s:
        rows = s.execute(select(SongEmbedding.content_hash, SongEmbedding.embedding)
                         .where(SongEmbedding.model_name == model_name).order_by(SongEmbedding.content_hash)).all()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, vectors=np.asarray([r.embedding for r in rows], dtype=np.float16),
                        content_hash=np.asarray([r.content_hash for r in rows]),
                        model=np.asarray(model_name), revision=np.asarray(revision))
    return len(rows)


def import_embeddings(engine: Engine, path: Path, model_name: str, revision: str) -> dict:
    """Carga un .npz de `export_embeddings` en las canciones con el mismo content_hash (las ids de BD pueden
    cambiar entre PCs). Las que faltan o cambiaron quedan para `app.cli embed`."""
    data = np.load(path)
    if str(data["model"]) != model_name or str(data["revision"]) != revision:
        raise ValueError(f"{path} es de {data['model']} @ {data['revision']}, no de {model_name} @ {revision}")
    by_hash = dict(zip(data["content_hash"].tolist(), l2_normalize(data["vectors"].astype(np.float32))))
    with Session(engine) as s, s.begin():
        songs = s.execute(select(Song.id, Song.content_hash)).all()
        done = dict(s.execute(select(SongEmbedding.song_id, SongEmbedding.content_hash)
                              .where(SongEmbedding.model_name == model_name)).all())
        todo = [x for x in songs if x.content_hash in by_hash and done.get(x.id) != x.content_hash]
        for x in todo:
            s.merge(SongEmbedding(song_id=x.id, model_name=model_name, embedding=by_hash[x.content_hash].tolist(),
                                  content_hash=x.content_hash))
    return {"model": model_name, "imported": len(todo),
            "already": sum(1 for x in songs if x.content_hash in by_hash) - len(todo),
            "not_in_file": sum(1 for x in songs if x.content_hash not in by_hash)}


def pgvector_top(engine: Engine, model_name: str, query_vector: np.ndarray, k: int = 10) -> list[tuple[int, float]]:
    """Búsqueda exacta en Postgres: (song_id, coseno) ordenados por distancia coseno ascendente."""
    q = l2_normalize(query_vector)[0].tolist()
    dist = SongEmbedding.embedding.cosine_distance(q)
    with Session(engine) as s:
        rows = s.execute(select(SongEmbedding.song_id, dist).where(SongEmbedding.model_name == model_name)
                         .order_by(dist, SongEmbedding.song_id).limit(k)).all()
    return [(int(song_id), 1.0 - float(d)) for song_id, d in rows]
