import { Mic } from "lucide-react";
import { Equalizer } from "@/components/ui/Equalizer";
import { Tooltip } from "@/components/ui/Tooltip";
import { useSpeechRecognition } from "@/hooks/useSpeechRecognition";
import { cn } from "@/lib/cn";

type VoiceButtonProps = {
  onTranscript: (text: string) => void;
  className?: string;
};

export function VoiceButton({ onTranscript, className }: VoiceButtonProps) {
  const { supported, listening, start, stop } = useSpeechRecognition(onTranscript);

  return (
    <Tooltip
      label={
        supported
          ? listening
            ? "Escuchando… haz clic para detener"
            : "Dictar tu búsqueda (Chrome / Edge)"
          : "Tu navegador no soporta reconocimiento de voz"
      }
    >
      <button
        type="button"
        onClick={() => (listening ? stop() : start())}
        disabled={!supported}
        aria-label={listening ? "Detener dictado" : "Buscar hablando"}
        className={cn(
          "relative inline-flex h-9 shrink-0 cursor-pointer items-center justify-center gap-1.5 rounded-full text-muted transition hover:bg-elevated hover:text-fg",
          "disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-muted",
          listening
            ? "border border-accent/50 bg-accent/15 px-3 text-highlight shadow-lg shadow-accent/25 hover:bg-accent/20"
            : "w-9",
          className,
        )}
      >
        {listening ? (
          <>
            <span
              className="pointer-events-none absolute inset-0 animate-ping rounded-full bg-accent/20"
              aria-hidden="true"
            />
            <Equalizer className="relative h-3 text-accent" />
            <span className="relative hidden text-[11px] font-medium sm:inline">Escuchando…</span>
          </>
        ) : (
          <Mic className="h-4 w-4" />
        )}
      </button>
    </Tooltip>
  );
}
