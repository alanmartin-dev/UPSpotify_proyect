import type {
  AudioSearchResponse,
  CatalogHealth,
  MusicRepository,
  SearchResponse,
} from "@/services/types";

const TOP_K = 10;
const RELATED_K = 3;

/** Error de la API con el mensaje legible que manda FastAPI en `detail`. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function parse<T>(response: Response): Promise<T> {
  if (response.ok) return (await response.json()) as T;
  let message = `Error ${response.status}`;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") message = body.detail;
  } catch {
    // respuesta sin JSON: queda el código
  }
  throw new ApiError(response.status, message);
}

/**
 * Repositorio contra el backend real (docs/api-contract.md + contract-proposal.md).
 * `baseUrl` "/" (o "") = mismo origen: nginx del contenedor `web` pasa /api al backend.
 */
export class HttpMusicRepository implements MusicRepository {
  private readonly base: string;

  constructor(baseUrl: string) {
    this.base = baseUrl.replace(/\/+$/, "");
  }

  async health(): Promise<CatalogHealth> {
    return parse<CatalogHealth>(
      await fetch(`${this.base}/api/health`, { headers: { Accept: "application/json" } }),
    );
  }

  async search(query: string, genre?: string): Promise<SearchResponse> {
    const params = new URLSearchParams({
      q: query,
      topK: String(TOP_K),
      relatedK: String(RELATED_K),
    });
    if (genre) {
      params.set("genre", genre);
    }
    return parse<SearchResponse>(await fetch(`${this.base}/api/search?${params}`));
  }

  async searchAudio(audio: Blob, filename: string): Promise<AudioSearchResponse> {
    const form = new FormData();
    form.append("file", audio, filename);
    form.append("topK", String(TOP_K));
    form.append("relatedK", String(RELATED_K));
    return parse<AudioSearchResponse>(
      await fetch(`${this.base}/api/search/audio`, { method: "POST", body: form }),
    );
  }
}
