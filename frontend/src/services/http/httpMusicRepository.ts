import type { CatalogHealth, MusicRepository, SearchResponse } from "@/services/types";

/**
 * Cliente HTTP contra el search-service (FastAPI):
 *   GET /api/health
 *   GET /api/search?q=<consulta>&topK=10&relatedK=3[&genre=<genero>]
 */
export class HttpMusicRepository implements MusicRepository {
  private readonly baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
  }

  async health(): Promise<CatalogHealth> {
    const response = await fetch(`${this.baseUrl}/api/health`, {
      headers: { Accept: "application/json" },
    });
    if (!response.ok) {
      throw new Error(`Error al consultar salud del backend (${response.status})`);
    }
    return (await response.json()) as CatalogHealth;
  }

  async search(query: string, genre?: string): Promise<SearchResponse> {
    const params = new URLSearchParams({
      q: query,
      topK: "10",
      relatedK: "3",
    });
    if (genre && genre !== "all") {
      params.set("genre", genre);
    }

    const response = await fetch(`${this.baseUrl}/api/search?${params.toString()}`, {
      headers: { Accept: "application/json" },
    });

    if (!response.ok) {
      throw new Error(`Error al buscar recomendaciones (${response.status})`);
    }

    return (await response.json()) as SearchResponse;
  }
}
