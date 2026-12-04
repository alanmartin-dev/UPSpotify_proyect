import { HttpMusicRepository } from "@/services/http/httpMusicRepository";
import { MockMusicRepository } from "@/services/mock/mockMusicRepository";
import type { MusicRepository } from "@/services/types";

const baseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();

/**
 * Punto único de conexión con los datos.
 *
 * Con VITE_API_BASE_URL definido (p. ej. "/" detrás del nginx del contenedor, o
 * "http://localhost:8000" en desarrollo) se usa el backend real; si no, el mock.
 */
export const musicRepository: MusicRepository = baseUrl
  ? new HttpMusicRepository(baseUrl)
  : new MockMusicRepository();

/** El backend real acepta búsqueda por fragmento de audio (POST /api/search/audio). */
export const audioSearchAvailable = typeof musicRepository.searchAudio === "function";
