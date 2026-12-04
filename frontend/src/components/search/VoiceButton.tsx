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
          ? "Dictar tu búsqueda (Chrome / Edge)"
          : "Tu navegador no soporta reconocimiento de voz"
      }
    >
      <button
        type="button"
        onClick={() => (listening ? stop() : start())}
        disabled={!supported}
        aria-label={listening ? "Detener dictado" : "Buscar hablando"}
        className={cn(
          "grid h-9 w-9 shrink-0 place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg",
          "disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-muted",
          listening && "bg-accent/15 text-accent hover:bg-accent/20 hover:text-accent",
          className,
        )}
      >
        {listening ? <Equalizer className="h-3 text-accent" /> : <Mic className="h-4 w-4" />}
      </button>
    </Tooltip>
  );
}
