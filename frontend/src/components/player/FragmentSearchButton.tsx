import { AudioLines, Loader2 } from "lucide-react";
import { Tooltip } from "@/components/ui/Tooltip";
import { useAudioSearch } from "@/hooks/useAudioSearch";
import { cn } from "@/lib/cn";
import type { Track } from "@/services/types";

/**
 * Busca con el fragmento de iTunes de la canción que suena (su previewUrl, 30 s con música):
 * el navegador lo descarga (el CDN de Apple permite CORS) y lo manda a POST /api/search/audio.
 */
export function FragmentSearchButton({ track, className }: { track: Track; className?: string }) {
  const { busy, error, searchAudio } = useAudioSearch();

  const run = async () => {
    if (!track.previewUrl) return;
    try {
      const response = await fetch(track.previewUrl);
      if (!response.ok) throw new Error();
      await searchAudio(await response.blob(), "fragmento-itunes.m4a");
    } catch {
      // searchAudio maneja sus propios errores; aquí solo falla la descarga del preview
    }
  };

  return (
    <div className="relative">
      <Tooltip label={busy ? "Transcribiendo el fragmento…" : "Buscar con este fragmento (Whisper)"}>
        <button
          type="button"
          onClick={() => void run()}
          disabled={busy || !track.previewUrl}
          aria-label="Buscar con el fragmento de esta canción"
          className={cn(
            "grid h-9 w-9 shrink-0 place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg disabled:cursor-not-allowed disabled:opacity-40",
            busy && "text-accent",
            className,
          )}
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <AudioLines className="h-4 w-4" />}
        </button>
      </Tooltip>
      {(busy || error) && (
        <p
          role="status"
          className="absolute bottom-full left-0 z-50 mb-3 w-64 rounded-lg border border-line bg-elevated px-3 py-2 text-xs text-fg shadow-xl shadow-black/50"
        >
          {error ?? "Transcribiendo el fragmento de iTunes con Whisper…"}
        </p>
      )}
    </div>
  );
}
