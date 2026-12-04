"""Puertos (interfaces): el resto del sistema depende de estos, no de implementaciones concretas."""

from typing import Protocol

from app.domain.models import Lyrics, Query, SearchLogEntry, SongRecord, TrackMeta, Transcription


class MusicSource(Protocol):
    def tracks_by_artist(self, artist: str) -> list[TrackMeta]: ...


class LyricsSource(Protocol):
    def lyrics_for(self, track: TrackMeta) -> Lyrics | None: ...


class Preprocessor(Protocol):
    def song_document(self, title: str, artist: str, lyrics: str, language: str) -> list[str]: ...

    def query(self, text: str) -> list[str]: ...

    def query_all(self, text: str) -> list[str]: ...


class Retriever(Protocol):
    """Modelo de recuperación: puntúa cada canción frente a una consulta."""

    song_ids: list[int]

    def scores(self, query: Query): ...  # np.ndarray alineado con song_ids, valores en [0, 1]


class SongRepository(Protocol):
    def get_many(self, ids: list[int]) -> dict[int, SongRecord]: ...

    def genres(self) -> dict[int, str]: ...  # id → género de todas las canciones


class Recommender(Protocol):
    def recommend(self, top_ids: list[int], k: int = 3) -> dict[int, list[tuple[int, float]]]: ...


class SearchLog(Protocol):
    def record(self, entry: SearchLogEntry) -> None: ...


class Transcriber(Protocol):
    """Reconocimiento de voz: bytes de un audio (wav, mp3, m4a, webm…) → texto. ValueError si no se puede leer."""

    model_name: str

    def transcribe(self, audio: bytes) -> Transcription: ...
