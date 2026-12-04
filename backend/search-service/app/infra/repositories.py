"""Implementaciones del puerto SongRepository: en memoria (tests) y Postgres (runtime)."""

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.domain.models import SongRecord
from app.infra.orm import Song

_FIELDS = ("id", "title", "artist", "album", "genre", "year", "duration_ms", "cover_url", "preview_url",
           "external_url", "lyrics", "language")


class InMemorySongRepository:
    def __init__(self, songs: list[SongRecord]):
        self._songs = {s.id: s for s in songs}

    def get_many(self, ids: list[int]) -> dict[int, SongRecord]:
        return {i: self._songs[i] for i in ids if i in self._songs}

    def genres(self) -> dict[int, str]:
        return {i: s.genre for i, s in self._songs.items()}

    def artists(self) -> dict[int, str]:
        return {i: s.artist for i, s in self._songs.items()}


class PostgresSongRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def get_many(self, ids: list[int]) -> dict[int, SongRecord]:
        columns = [getattr(Song, f) for f in _FIELDS]
        with Session(self.engine) as session:
            rows = session.execute(select(*columns).where(Song.id.in_(ids))).all()
        return {row.id: SongRecord(**dict(zip(_FIELDS, row))) for row in rows}

    def genres(self) -> dict[int, str]:
        with Session(self.engine) as session:
            return dict(session.execute(select(Song.id, Song.genre)).all())

    def artists(self) -> dict[int, str]:
        with Session(self.engine) as session:
            return dict(session.execute(select(Song.id, Song.artist)).all())
