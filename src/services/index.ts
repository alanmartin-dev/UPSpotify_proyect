import { MockMusicRepository } from "@/services/mock/mockMusicRepository";
import type { MusicRepository } from "@/services/types";

const baseUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;

/**
 * Punto único de conexión con los datos.
 *
 * Hoy usa el mock. Cuando exista el backend, basta con definir
 * VITE_API_BASE_URL y crear HttpMusicRepository: los componentes no cambian.
 */
export const musicRepository: MusicRepository = new MockMusicRepository();

if (baseUrl) {
  // Intencionalmente visible: recuerda que el mock sigue activo hasta conectar el back.
  console.info(
    `[UPSpotify] VITE_API_BASE_URL definido (${baseUrl}), pero el prototipo usa MockMusicRepository.`,
  );
}
