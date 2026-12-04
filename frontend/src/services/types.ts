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
  snippet?: string;
};

export type SearchMeta = {
  model: string;
  tookMs: number;
  candidates: number;
  noMatch?: boolean;
  message?: string;
};

export type SearchResponse = {
  query: string;
  /** Hasta 10 canciones con similitud > 0, ordenadas de mayor a menor. */
  results: RankedTrack[];
  /** trackId -> hasta 3 relacionadas, fuera del top-10. */
  related: Record<string, RankedTrack[]>;
  meta: SearchMeta;
};

export type CatalogHealth = {
  status: string;
  songs: number;
  model: string;
  genres: string[];
};

export interface MusicRepository {
  search(query: string, genre?: string): Promise<SearchResponse>;
  health?(): Promise<CatalogHealth>;
}
