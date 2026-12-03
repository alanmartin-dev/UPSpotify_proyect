"""Puertos (interfaces): el resto del sistema depende de estos, no de implementaciones concretas."""

from typing import Protocol

from app.domain.models import Lyrics, TrackMeta


class MusicSource(Protocol):
    def tracks_by_artist(self, artist: str) -> list[TrackMeta]: ...


class LyricsSource(Protocol):
    def lyrics_for(self, track: TrackMeta) -> Lyrics | None: ...


class Preprocessor(Protocol):
    def song_document(self, title: str, artist: str, lyrics: str, language: str) -> list[str]: ...

    def query(self, text: str) -> list[str]: ...


class Retriever(Protocol):
    """Modelo de recuperación: puntúa cada canción frente a los términos de una consulta."""

    song_ids: list[int]

    def scores(self, terms: list[str]): ...  # np.ndarray alineado con song_ids, valores en [0, 1]
