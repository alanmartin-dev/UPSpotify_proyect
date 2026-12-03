"""Evaluación de la búsqueda sobre el corpus real: ¿en qué puesto queda cada canción?

Para cada canción se generan consultas como las haría un usuario (título, título + artista, un verso
de su letra) y se mide su posición en el ranking completo (mismo desempate por id que top_k).
"""

import random

import numpy as np

from app.domain.models import SongRecord
from app.services.search_service import SearchService

KINDS = ("título", "título + artista", "verso")
MIN_VERSE_WORDS = 6


def song_rank(service: SearchService, text: str, song_id: int) -> int:
    scores = np.clip(np.asarray(service.retriever.scores(service.build_query(text)), dtype=float), 0.0, 1.0)
    ids = np.asarray(service.retriever.song_ids)
    own = scores[ids == song_id][0]
    return int((scores > own).sum() + ((scores == own) & (ids < song_id)).sum()) + 1


def pick_verse(song: SongRecord, seed: int) -> str | None:
    """Una línea de la letra con ≥ 6 palabras, elegida con semilla propia de la canción (reproducible)."""
    lines = [line.strip() for line in song.lyrics.splitlines() if len(line.split()) >= MIN_VERSE_WORDS]
    return random.Random(f"{seed}:{song.id}").choice(lines) if lines else None


def query_for(song: SongRecord, kind: str, seed: int) -> str | None:
    if kind == "título":
        return song.title
    if kind == "título + artista":
        return f"{song.title} {song.artist}"
    return pick_verse(song, seed)


def evaluate_songs(service: SearchService, songs: list[SongRecord], kinds=KINDS, seed: int = 42) -> dict:
    report = {}
    for kind in kinds:
        ranks, misses = [], []
        for song in songs:
            text = query_for(song, kind, seed)
            if text is None:
                continue
            rank = song_rank(service, text, song.id)
            ranks.append(rank)
            if rank > 10:
                misses.append({"id": song.id, "title": song.title, "artist": song.artist, "query": text, "rank": rank})
        r = np.array(ranks)
        report[kind] = {"n": len(r), "top1": float((r == 1).mean()), "top10": float((r <= 10).mean()),
                        "mrr": float((1 / r).mean()), "misses": sorted(misses, key=lambda m: -m["rank"])}
    return report
