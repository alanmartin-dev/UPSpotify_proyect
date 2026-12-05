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

/**
 * Implementación de demostración del repositorio.
 *
 * Simula lo que hará el backend real: recibe la consulta, calcula un ranking
 * (aquí determinístico por consulta) y devuelve 10 resultados más 3
 * recomendaciones por cada uno, sin repetir canciones entre grupos.
 */
export class MockMusicRepository implements MusicRepository {
  async catalog(_limit: number): Promise<Track[]> {
    throw new Error("El catálogo de Inicio requiere una conexión con el backend.");
  }

  async search(query: string): Promise<SearchResponse> {
    const startedAt = performance.now();
    await delay(380 + Math.round(Math.random() * 240));

    const normalized = query.trim().toLowerCase();
    const random = mulberry32(hashQuery(normalized));

    const pool = shuffle(MOCK_TRACKS, random);
    const top = pool.slice(0, TOP_K);
    const rest = pool.slice(TOP_K);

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
        model: "cosine-similarity · mock-embeddings",
        tookMs: Math.round(performance.now() - startedAt),
        candidates: MOCK_TRACKS.length,
      },
    };
  }
}
