"""Tabla songs → clean_text. Solo procesa las canciones pendientes (clean_text IS NULL).

load-songs pone clean_text = NULL cuando cambia una letra, así que este paso es idempotente.
"""

from sqlalchemy import Engine, bindparam, func, select, update
from sqlalchemy.orm import Session

from app.domain.ports import Preprocessor
from app.infra.orm import Song


def preprocess_songs(engine: Engine, preprocessor: Preprocessor, reprocess_all: bool = False) -> dict[str, int]:
    with Session(engine) as session, session.begin():
        pending_before = session.scalar(select(func.count()).select_from(Song).where(Song.clean_text.is_(None)))
        query = select(Song.id, Song.title, Song.artist, Song.lyrics, Song.language)
        if not reprocess_all:
            query = query.where(Song.clean_text.is_(None))
        rows = session.execute(query).all()
        values = [
            {"song_id": song_id,
             "clean": " ".join(preprocessor.song_document(title, artist, lyrics, language))}
            for song_id, title, artist, lyrics, language in rows
        ]
        if values:
            session.connection().execute(
                update(Song.__table__).where(Song.__table__.c.id == bindparam("song_id"))
                .values(clean_text=bindparam("clean")),
                values,
            )
    return {"processed": len(values), "pending_before": pending_before}
