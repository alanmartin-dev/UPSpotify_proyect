"""Modelos de dominio (sin dependencias de frameworks)."""

from dataclasses import dataclass, field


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


@dataclass(frozen=True)
class Query:
    """Consulta lista para cualquier retriever.

    text        texto original (lo necesitarán los embeddings, F8)
    terms       stems sin stopwords (con fallback si todo eran stopwords)  → documento completo
    full_terms  stems de TODAS las palabras                               → título (indexado completo)
    """

    text: str
    terms: list[str]
    full_terms: list[str]


@dataclass(frozen=True)
class SongRecord:
    """Canción del corpus tal como la necesita la búsqueda (sin columnas internas de la BD)."""

    id: int
    title: str
    artist: str
    album: str | None
    genre: str
    year: int | None
    duration_ms: int | None
    cover_url: str | None
    preview_url: str | None
    external_url: str | None
    lyrics: str
    language: str


@dataclass(frozen=True)
class RankedSong:
    song: SongRecord
    score: float  # coseno en [0, 1]
    snippet: str  # 2–4 líneas de la letra original


@dataclass(frozen=True)
class RelatedSong:
    """Recomendación: canción + coseno con la canción del top a la que acompaña."""

    song: SongRecord
    score: float


NO_MATCH_MESSAGE = "No se encontraron canciones relacionadas"
WEAK_MATCH_MESSAGE = "Coincidencia débil: puede que la canción no esté en el catálogo o que la búsqueda tenga un error"


@dataclass(frozen=True)
class SearchResult:
    """Hasta k canciones con score > 0. Si ninguna comparte palabras con la consulta: no_match."""

    query: str
    terms: list[str]
    results: list[RankedSong]
    model: str
    took_ms: float
    candidates: int
    no_match: bool = False
    weak_match: bool = False  # hay resultados, pero ninguna canción tiene todas las palabras de la consulta
    related: dict[int, list[RelatedSong]] = field(default_factory=dict)  # id del resultado → ≤ 3


@dataclass(frozen=True)
class SearchLogEntry:
    """Una búsqueda atendida (tabla search_log): para auditar latencia y resultados."""

    query: str
    terms: list[str]   # términos de la consulta ya preprocesados
    model: str
    origin: str        # "text" (F6) · "voice" (F7)
    latency_ms: float
    top_ids: list[int]
    transcription: str | None = None  # solo búsquedas por voz


@dataclass(frozen=True)
class Transcription:
    """Lo que el reconocimiento de voz entendió de un audio (F7)."""

    text: str               # "" si no entendió nada
    language: str | None    # código ISO 639-1 ("es", "en") o None si no hubo voz
    duration_s: float       # duración del audio recibido
