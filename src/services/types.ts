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
};

export type SearchMeta = {
  model: string;
  tookMs: number;
  candidates: number;
};

export type SearchResponse = {
  query: string;
  /** Exactamente 10, ordenadas de mayor a menor similitud. */
  results: RankedTrack[];
  /** trackId -> exactamente 3 relacionadas, fuera del top-10. */
  related: Record<string, RankedTrack[]>;
  meta: SearchMeta;
};

export interface MusicRepository {
  search(query: string): Promise<SearchResponse>;
}
