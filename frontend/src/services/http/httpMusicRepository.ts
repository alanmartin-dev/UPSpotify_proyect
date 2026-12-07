import type {
  AudioSearchResponse,
  MusicRepository,
  SearchModel,
  SearchResponse,
  Track,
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

/** `?model=embed|tfidf` en la dirección elige el modelo del backend (F8) y se recuerda: la barra de búsqueda navega sin él. */
function searchModel(): string | null {
  const fromUrl = new URLSearchParams(window.location.search).get("model");
  if (fromUrl) localStorage.setItem("searchModel", fromUrl);
  return localStorage.getItem("searchModel");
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

  async catalog(limit: number): Promise<Track[]> {
    const params = new URLSearchParams({ limit: String(limit) });
    const body = await parse<{ tracks: Track[] }>(
      await fetch(`${this.base}/api/catalog?${params}`),
    );
    return body.tracks;
  }

  async search(query: string, genre?: string, model?: SearchModel): Promise<SearchResponse> {
    const params = new URLSearchParams({ q: query, topK: String(TOP_K), relatedK: String(RELATED_K) });
    if (genre) params.set("genre", genre);
    const chosenModel = model ?? searchModel();
    if (chosenModel) params.set("model", chosenModel);
    return parse<SearchResponse>(await fetch(`${this.base}/api/search?${params}`));
  }

  /** Embeddings solo existe si el backend cargó los vectores y el modelo Qwen3 (si no, model=embed da 503). */
  async availableModels(): Promise<SearchModel[]> {
    const body = await parse<{ models?: string[] }>(await fetch(`${this.base}/api/health`));
    const models = body.models ?? ["tfidf"];
    return models.filter((m): m is SearchModel => m === "tfidf" || m === "embed");
  }

  async searchAudio(audio: Blob, filename: string): Promise<AudioSearchResponse> {
    const form = new FormData();
    form.append("file", audio, filename);
    form.append("topK", String(TOP_K));
    form.append("relatedK", String(RELATED_K));
    const model = searchModel();
    if (model) form.append("model", model);
    return parse<AudioSearchResponse>(
      await fetch(`${this.base}/api/search/audio`, { method: "POST", body: form }),
    );
  }
}
