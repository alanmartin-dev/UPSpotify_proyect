"""Métricas de evaluación: posición de la canción correcta y precisión de las recomendaciones."""

import numpy as np


def rank_of(scores: np.ndarray, ids: np.ndarray, target: int) -> int | None:
    """Puesto de `target` con el mismo orden que top_k (score ↓, empate por id ↑).
    None si su score es 0: la búsqueda (solo score > 0) nunca la devolvería."""
    own = scores[ids == target][0]
    if own <= 0:
        return None
    return int((scores > own).sum() + ((scores == own) & (ids < target)).sum()) + 1


def summarize_ranks(ranks: list[int | None]) -> dict:
    found = np.array([r is not None for r in ranks])
    r = np.array([r if r is not None else np.inf for r in ranks], dtype=float)
    return {"n": len(ranks), "recall@1": float((r == 1).mean()), "recall@10": float((r <= 10).mean()),
            "mrr": float(np.where(found, 1 / r, 0).mean()), "no_encontrada": float((~found).mean())}


def random_precision_at_k(n_relevant: int, n_candidates: int) -> float:
    """Precisión esperada al recomendar al azar: relevantes / candidatas (no depende de k)."""
    return n_relevant / n_candidates


def title_group(songs) -> dict[int, str]:
    """'título único' / 'título repetido' (mismo título normalizado en otra canción del corpus)."""
    from collections import Counter

    from app.nlp.preprocess import normalize

    counts = Counter(normalize(s.title) for s in songs)
    return {s.id: "título único" if counts[normalize(s.title)] == 1 else "título repetido" for s in songs}


def songs_by_artist(songs) -> dict[str, list[int]]:
    by: dict[str, list[int]] = {}
    for s in songs:
        by.setdefault(s.artist, []).append(s.id)
    return by


def same_artist_baseline(seed_song, by_artist: dict[str, list[int]], k: int, rng) -> list[int]:
    """Línea base: hasta k canciones al azar del mismo artista (sin la propia)."""
    others = [i for i in by_artist.get(seed_song.artist, []) if i != seed_song.id]
    return rng.sample(others, min(k, len(others)))
