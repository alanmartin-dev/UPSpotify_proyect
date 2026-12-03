"""Modelos de dominio (sin dependencias de frameworks)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TrackMeta:
    """Metadatos de una canción tal como los entrega una fuente musical."""

    external_id: str
    title: str
    artist: str
    album: str | None
    source_genre: str | None
    year: int | None
    duration_ms: int | None
    cover_url: str | None
    preview_url: str | None
    external_url: str | None


@dataclass(frozen=True)
class Lyrics:
    text: str | None
    instrumental: bool
