export type Track = {
  id: string;
  title: string;
  artist: string;
  album?: string;
  coverUrl?: string;
  previewUrl: string | null;
  durationMs: number;
  genres: string[];
  year?: number;
  externalUrl?: string;
};

/** Una canción con su puntuación de similitud (coseno normalizada 0..1). */
export type RankedTrack = {
  track: Track;
  score: number;
  /** Fragmento de letra con los términos de la consulta (backend real; contract-proposal §1). */
  snippet?: string;
};

export type SearchMeta = {
  model: string;
  tookMs: number;
  candidates: number;
  /** Sin canciones relacionadas con la consulta (contract-proposal §4). */
  noMatch?: boolean;
  message?: string;
  /** Solo búsqueda por audio (contract-proposal §3). */
  transcriber?: string;
  language?: string | null;
  transcribeMs?: number;
  audioSeconds?: number;
};

export type SearchResponse = {
  query: string;
  /** Hasta 10 canciones con similitud > 0, ordenadas de mayor a menor. */
  results: RankedTrack[];
  /** trackId -> hasta 3 relacionadas, fuera del top-10. */
  related: Record<string, RankedTrack[]>;
  meta: SearchMeta;
};

/** Respuesta de POST /api/search/audio: la búsqueda normal más lo que se entendió del audio. */
export type AudioSearchResponse = SearchResponse & {
  transcription: string;
};

export type CatalogHealth = {
  status: string;
  songs: number;
  model: string;
  genres: string[];
};

export interface MusicRepository {
  search(query: string, genre?: string): Promise<SearchResponse>;
  /** Búsqueda por un fragmento de audio (solo con el backend real). */
  searchAudio?(audio: Blob, filename: string): Promise<AudioSearchResponse>;
  /** Estado del catálogo en vivo (GET /api/health). */
  health?(): Promise<CatalogHealth>;
}
