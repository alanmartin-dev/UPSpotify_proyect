import { HttpMusicRepository } from "@/services/http/httpMusicRepository";
import { MockMusicRepository } from "@/services/mock/mockMusicRepository";
import type { MusicRepository } from "@/services/types";

const baseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();

/**
 * Punto único de conexión con los datos.
 *
 * Si VITE_API_BASE_URL está definido (ej. http://localhost:8000), habla con el backend real.
 * Si está vacío, usa MockMusicRepository para que el prototipo funcione sin backend.
 */
export const musicRepository: MusicRepository = baseUrl
  ? new HttpMusicRepository(baseUrl)
  : new MockMusicRepository();
