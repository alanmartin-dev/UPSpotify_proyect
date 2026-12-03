"""Puertos (interfaces): el resto del sistema depende de estos, no de implementaciones concretas."""

from typing import Protocol

from app.domain.models import Lyrics, TrackMeta


class MusicSource(Protocol):
    def tracks_by_artist(self, artist: str) -> list[TrackMeta]: ...


class LyricsSource(Protocol):
    def lyrics_for(self, track: TrackMeta) -> Lyrics | None: ...
