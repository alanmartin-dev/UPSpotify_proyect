"""Corpus → BD: sincroniza data/canciones.csv con la tabla `songs`.

La BD queda como espejo exacto del CSV:
- fila nueva            → INSERT
- letra/título cambiado → UPDATE (nuevo content_hash, clean_text = NULL para que F2 la reprocese)
- fila igual            → no se toca (idempotente)
- fila que ya no está   → DELETE
Todo en una sola transacción.
"""

import csv
import hashlib
from pathlib import Path

from sqlalchemy import Engine, delete, insert, select, update
from sqlalchemy.orm import Session

from app.infra.orm import Song

_TEXT_COLUMNS = (
    "source", "external_id", "title", "artist", "album", "genre", "source_genre", "cover_url",
    "preview_url", "external_url", "lyrics", "lyrics_source", "language",
)


def content_hash(title: str, artist: str, lyrics: str) -> str:
    return hashlib.sha256("\x1f".join((title, artist, lyrics)).encode()).hexdigest()


def _int_or_none(value: str) -> int | None:
    return int(value) if value else None


def song_from_row(row: dict) -> dict:
    values = {c: (row[c] or None) for c in _TEXT_COLUMNS}
    values["year"] = _int_or_none(row["year"])
    values["duration_ms"] = _int_or_none(row["duration_ms"])
    values["content_hash"] = content_hash(row["title"], row["artist"], row["lyrics"])
    return values


def load_songs(engine: Engine, csv_path: Path) -> dict[str, int]:
    rows = [song_from_row(r) for r in csv.DictReader(Path(csv_path).open(encoding="utf-8"))]
    incoming = {(r["source"], r["external_id"]): r for r in rows}

    with Session(engine) as session, session.begin():
        existing = {
            (source, ext): (song_id, h)
            for song_id, source, ext, h in session.execute(
                select(Song.id, Song.source, Song.external_id, Song.content_hash)
            )
        }
        to_insert = [r for key, r in incoming.items() if key not in existing]
        to_update = [(existing[key][0], r) for key, r in incoming.items()
                     if key in existing and existing[key][1] != r["content_hash"]]
        to_delete = [song_id for key, (song_id, _) in existing.items() if key not in incoming]

        if to_insert:
            session.execute(insert(Song), to_insert)
        for song_id, values in to_update:
            session.execute(update(Song).where(Song.id == song_id).values(**values, clean_text=None))
        if to_delete:
            session.execute(delete(Song).where(Song.id.in_(to_delete)))

    return {
        "inserted": len(to_insert),
        "updated": len(to_update),
        "unchanged": len(incoming) - len(to_insert) - len(to_update),
        "deleted": len(to_delete),
    }
