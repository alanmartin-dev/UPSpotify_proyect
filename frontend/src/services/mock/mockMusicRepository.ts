import type { MusicRepository, RankedTrack, SearchResponse, Track } from "@/services/types";
import { MOCK_TRACKS } from "@/services/mock/mockData";

const TOP_K = 10;
const RELATED_K = 3;

function hashQuery(query: string): number {
  let hash = 2166136261;
  for (let i = 0; i < query.length; i += 1) {
    hash ^= query.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function mulberry32(seed: number): () => number {
  let state = seed;
  return () => {
    state += 0x6d2b79f5;
    let value = state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4_294_967_296;
  };
}

function shuffle<T>(items: T[], random: () => number): T[] {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function clampScore(value: number): number {
  return Math.min(0.999, Math.max(0.5, value));
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

const MOCK_GENRE_KEYWORDS: Record<string, string[]> = {
  rock: ["rock", "punk", "alternative", "shoegaze"],
  electronic: ["electr", "synthwave", "chillwave", "house", "ambient", "synth pop"],
  hiphop: ["hop", "lo-fi", "rap", "chill", "cumbia", "latino"],
};

function matchesMockGenre(track: Track, genre?: string): boolean {
  if (!genre || genre === "all") return true;
  const keywords = MOCK_GENRE_KEYWORDS[genre.toLowerCase()];
  if (!keywords) return true;
  return track.genres.some((g) => {
    const lower = g.toLowerCase();
    return keywords.some((kw) => lower.includes(kw));
  });
}

/**
 * Implementación de demostración del repositorio.
 *
 * Simula lo que hará el backend real: recibe la consulta y el género opcional,
 * calcula un ranking determinístico y devuelve hasta 10 resultados más 3
 * recomendaciones por cada uno, sin repetir canciones entre grupos.
 */
export class MockMusicRepository implements MusicRepository {
  async search(query: string, genre?: string): Promise<SearchResponse> {
    const startedAt = performance.now();
    await delay(260 + Math.round(Math.random() * 180));

    const normalized = query.trim().toLowerCase();
    const activeGenre = genre && genre !== "all" ? genre.toLowerCase() : undefined;

    // Simula el comportamiento real de noMatch para consultas numéricas o sin sentido
    if (/^\d+$/.test(normalized) || normalized === "xyzqerty") {
      return {
        query,
        results: [],
        related: {},
        meta: {
          model: "cosine-similarity · mock-embeddings",
          tookMs: Math.round(performance.now() - startedAt),
          candidates: MOCK_TRACKS.length,
          noMatch: true,
          message: "No se encontraron canciones relacionadas",
        },
      };
    }

    const candidates = activeGenre
      ? MOCK_TRACKS.filter((track) => matchesMockGenre(track, activeGenre))
      : MOCK_TRACKS;

    const random = mulberry32(hashQuery(`${normalized}|${activeGenre ?? "all"}`));
    const pool = shuffle(candidates, random);
    const top = pool.slice(0, TOP_K);

    // Las 3 recomendaciones priorizan el mismo género y nunca repiten el top
    const topIds = new Set(top.map((t) => t.id));
    const sameGenreRest = pool.slice(TOP_K);
    const otherRest = shuffle(
      MOCK_TRACKS.filter((t) => !topIds.has(t.id) && !sameGenreRest.includes(t)),
      random,
    );
    const rest = [...sameGenreRest, ...otherRest];

    const results: RankedTrack[] = top.map((track, index) => ({
      track,
      score: clampScore(0.978 - index * 0.023 - random() * 0.014),
    }));

    const related: Record<string, RankedTrack[]> = {};
    results.forEach((result, groupIndex) => {
      const chunk = rest.slice(groupIndex * RELATED_K, groupIndex * RELATED_K + RELATED_K);
      related[result.track.id] = chunk.map((track: Track, index) => ({
        track,
        score: clampScore(0.94 - groupIndex * 0.012 - index * 0.031 - random() * 0.01),
      }));
    });

    return {
      query,
      results,
      related,
      meta: {
        model: activeGenre
          ? `cosine-similarity · mock (${activeGenre})`
          : "cosine-similarity · mock-embeddings",
        tookMs: Math.round(performance.now() - startedAt),
        candidates: candidates.length,
      },
    };
  }
}
