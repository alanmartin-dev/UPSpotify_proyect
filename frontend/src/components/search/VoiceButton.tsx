import { Loader2, Mic, Square } from "lucide-react";
import { Equalizer } from "@/components/ui/Equalizer";
import { Tooltip } from "@/components/ui/Tooltip";
import { MAX_RECORDING_SECONDS, useAudioRecorder } from "@/hooks/useAudioRecorder";
import { useAudioSearch } from "@/hooks/useAudioSearch";
import { useLiveCaption } from "@/hooks/useLiveCaption";
import { useSpeechRecognition } from "@/hooks/useSpeechRecognition";
import { cn } from "@/lib/cn";
import { formatDuration } from "@/lib/format";
import { audioSearchAvailable } from "@/services";

type VoiceButtonProps = {
  onTranscript: (text: string) => void;
  /** Palabras que se van oyendo mientras se graba (para mostrarlas en el buscador). */
  onInterim?: (text: string) => void;
  className?: string;
};

const buttonClass =
  "grid h-9 w-9 shrink-0 place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-muted";

/** Con backend: graba y busca con Whisper (POST /api/search/audio). Sin backend: Web Speech API. */
export function VoiceButton(props: VoiceButtonProps) {
  return audioSearchAvailable ? <RecorderVoiceButton {...props} /> : <BrowserVoiceButton {...props} />;
}

function RecorderVoiceButton({ onInterim, className }: VoiceButtonProps) {
  const { busy, error: searchError, searchAudio } = useAudioSearch();
  const caption = useLiveCaption((text) => onInterim?.(text));
  const recorder = useAudioRecorder((audio, filename) => {
    caption.stop();
    void searchAudio(audio, filename);
  });
  const { supported, recording, elapsed, error: micError } = recorder;
  const error = micError ?? searchError;

  const start = async () => {
    onInterim?.("");
    if (await recorder.start()) caption.start();
  };
  const stop = () => {
    caption.stop();
    recorder.stop();
  };
  const recordingText =
    `● ${formatDuration(elapsed * 1000)} / ${formatDuration(MAX_RECORDING_SECONDS * 1000)} · ` +
    (caption.supported
      ? "lo que oigo aparece en el buscador; pulsa ■ para buscar"
      : "pulsa ■ para buscar (tu navegador no muestra las palabras en vivo)");

  const label = !supported
    ? "Tu navegador no permite grabar audio (usa http://localhost o https)"
    : busy
      ? "Transcribiendo con Whisper…"
      : recording
        ? "Detener y buscar"
        : "Canta o di un verso: se transcribe en el servidor";

  return (
    <div className="relative">
      <Tooltip label={label}>
        <button
          type="button"
          onClick={() => (recording ? stop() : void start())}
          disabled={!supported || busy}
          aria-label={recording ? "Detener grabación y buscar" : "Buscar con la voz"}
          className={cn(
            buttonClass,
            recording && "bg-accent/15 text-accent hover:bg-accent/20 hover:text-accent",
            className,
          )}
        >
          {busy ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : recording ? (
            <Square className="h-3.5 w-3.5 fill-current" />
          ) : (
            <Mic className="h-4 w-4" />
          )}
        </button>
      </Tooltip>
      {(error || busy || recording) && (
        <p
          role="status"
          className="absolute right-0 top-full z-50 mt-3 w-72 rounded-lg border border-line bg-elevated px-3 py-2 text-xs text-fg shadow-xl shadow-black/50"
        >
          {error ?? (busy ? "Transcribiendo con Whisper…" : recordingText)}
        </p>
      )}
    </div>
  );
}

function BrowserVoiceButton({ onTranscript, className }: VoiceButtonProps) {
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
