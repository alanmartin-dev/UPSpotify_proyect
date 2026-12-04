import { useCallback, useState } from "react";
import { useNavigate } from "react-router-dom";
import { musicRepository } from "@/services";
import { addRecentSearch } from "@/lib/recentSearches";

/**
 * Busca con un fragmento de audio (micrófono, archivo o el preview de iTunes que suena):
 * el backend lo transcribe con Whisper y se abren los resultados de lo que entendió.
 */
export function useAudioSearch() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const searchAudio = useCallback(
    async (audio: Blob, filename: string) => {
      if (!musicRepository.searchAudio) return;
      setBusy(true);
      setError(null);
      try {
        const response = await musicRepository.searchAudio(audio, filename);
        const heard = response.transcription.trim();
        if (!heard) {
          setError("No se reconoció letra en el audio. Prueba con un tramo cantado.");
          return;
        }
        addRecentSearch(heard);
        navigate(`/search?q=${encodeURIComponent(heard)}`);
      } catch (err) {
        setError(err instanceof Error ? err.message : "No se pudo buscar con el audio.");
      } finally {
        setBusy(false);
      }
    },
    [navigate],
  );

  return { busy, error, searchAudio, clearError: () => setError(null) };
}
