"""Traducción SearchResult → JSON del front (docs/api-contract.md, src/services/types.ts, contract-proposal.md).

Reglas de forma:
- `Track.id` es string; `genres` es una lista; `previewUrl` siempre está (null si no hay audio).
- Los demás opcionales (`album`, `coverUrl`, `year`, `externalUrl`) se omiten si faltan, nunca van como null.
- `related` tiene una entrada por cada resultado (lista vacía si no hubo recomendaciones).
- Sin resultados: `meta.noMatch = true` y `meta.message` (propuesta §4).
- Coincidencia débil (ninguna canción tiene todas las palabras): `meta.weakMatch = true` y `meta.message`.
"""

from app.domain.models import NO_MATCH_MESSAGE, WEAK_MATCH_MESSAGE, SearchResult, SongRecord

_OPTIONAL = (("album", "album"), ("coverUrl", "cover_url"), ("year", "year"), ("externalUrl", "external_url"))


def track(song: SongRecord) -> dict:
    out = {"id": str(song.id), "title": song.title, "artist": song.artist, "previewUrl": song.preview_url,
           "durationMs": song.duration_ms or 0, "genres": [song.genre]}
    out.update({key: getattr(song, attr) for key, attr in _OPTIONAL if getattr(song, attr) is not None})
    return out


def search_response(result: SearchResult) -> dict:
    meta = {"model": result.model, "tookMs": round(result.took_ms, 2), "candidates": result.candidates}
    if result.no_match:
        meta.update(noMatch=True, message=NO_MATCH_MESSAGE)
    elif result.weak_match:
        meta.update(weakMatch=True, message=WEAK_MATCH_MESSAGE)
    return {
        "query": result.query,
        "results": [{"track": track(r.song), "score": r.score, "snippet": r.snippet} for r in result.results],
        "related": {str(r.song.id): [{"track": track(rel.song), "score": rel.score}
                                     for rel in result.related.get(r.song.id, [])]
                    for r in result.results},
        "meta": meta,
    }
