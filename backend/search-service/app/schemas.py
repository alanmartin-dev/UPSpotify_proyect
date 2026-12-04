"""F5 — Esquemas Pydantic para contratos HTTP con el Frontend."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    n_songs: int
    n_clusters: int
    search_terms: int
    rec_terms: int


class GenreItem(BaseModel):
    genre: str
    count: int


class GenresResponse(BaseModel):
    genres: list[GenreItem]


class RecommendationOut(BaseModel):
    id: int
    title: str
    artist: str
    genre: str
    language: str
    score: float
    cover_url: str | None = None
    preview_url: str | None = None


class SongSearchResultOut(BaseModel):
    id: int
    title: str
    artist: str
    album: str | None = None
    genre: str
    language: str
    score: float
    cluster_id: int
    snippet: str
    cover_url: str | None = None
    preview_url: str | None = None
    external_url: str | None = None
    recommendations: list[RecommendationOut] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    genre: str | None = None
    total: int
    latency_ms: float
    terms: list[str]
    results: list[SongSearchResultOut]


class SongDetailOut(BaseModel):
    id: int
    title: str
    artist: str
    album: str | None = None
    genre: str
    language: str
    cluster_id: int
    lyrics: str
    cover_url: str | None = None
    preview_url: str | None = None
    external_url: str | None = None
    recommendations: list[RecommendationOut] = Field(default_factory=list)

class VoiceSearchResponse(BaseModel):
    transcription: str
    detected_language: str | None = None
    audio_duration_sec: float = 0.0
    genre: str | None = None
    total: int
    latency_ms: float
    terms: list[str]
    results: list[SongSearchResultOut]