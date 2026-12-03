import type { CSSProperties } from "react";
import {
  Music2,
  Pause,
  Play,
  SkipBack,
  SkipForward,
  Volume2,
  VolumeX,
} from "lucide-react";
import { Cover } from "@/components/ui/Cover";
import { FavoriteButton } from "@/components/ui/FavoriteButton";
import { cn } from "@/lib/cn";
import { clamp01, formatDuration } from "@/lib/format";
import { usePlayerStore } from "@/store/playerStore";

function fillStyle(percent: number): CSSProperties {
  return { "--fill": `${percent}%` } as CSSProperties;
}

export function PlayerBar() {
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);
  const progressMs = usePlayerStore((state) => state.progressMs);
  const durationMs = usePlayerStore((state) => state.durationMs);
  const volume = usePlayerStore((state) => state.volume);
  const muted = usePlayerStore((state) => state.muted);
  const toggle = usePlayerStore((state) => state.toggle);
  const next = usePlayerStore((state) => state.next);
  const prev = usePlayerStore((state) => state.prev);
  const seek = usePlayerStore((state) => state.seek);
  const setVolume = usePlayerStore((state) => state.setVolume);
  const toggleMute = usePlayerStore((state) => state.toggleMute);

  const progressPercent = durationMs > 0 ? clamp01(progressMs / durationMs) * 100 : 0;
  const volumePercent = muted ? 0 : volume * 100;
  const disabled = !current;
  const canPlay = Boolean(current?.previewUrl);
  const subtitle = !current
    ? "Elige una canción"
    : canPlay
      ? (current?.artist ?? "")
      : `${current?.artist ?? ""} · sin audio`;

  return (
    <footer className="relative z-20 border-t border-line/80 bg-surface/75 backdrop-blur-2xl">
      <div className="absolute left-0 top-0 h-0.5 w-full bg-line/60 sm:hidden" aria-hidden="true">
        <div
          className="h-full bg-gradient-to-r from-accent to-accent-soft transition-[width] duration-150"
          style={{ width: `${progressPercent}%` }}
        />
      </div>

      {/* Seek táctil en móvil: control invisible montado sobre la línea de progreso */}
      <input
        type="range"
        className="absolute inset-x-0 top-0 z-10 h-3 w-full cursor-pointer opacity-0 sm:hidden"
        min={0}
        max={Math.max(1, durationMs)}
        step={500}
        value={Math.min(progressMs, Math.max(1, durationMs))}
        onChange={(event) => seek(Number(event.target.value))}
        disabled={disabled}
        aria-label="Progreso de la canción"
      />

      <div className="mx-auto flex h-20 items-center gap-3 px-3 sm:h-24 sm:px-5">
        {/* Canción actual */}
        <div className="flex min-w-0 flex-1 items-center gap-3 sm:w-[30%] sm:flex-none">
          {current ? (
            <Cover track={current} size="md" />
          ) : (
            <div className="grid h-12 w-12 shrink-0 place-items-center rounded-lg border border-line bg-elevated text-muted">
              <Music2 className="h-4 w-4" />
            </div>
          )}
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{current?.title ?? "Nada sonando"}</p>
            <p className="truncate text-xs text-muted">{subtitle}</p>
          </div>
          {current && <FavoriteButton track={current} className="hidden sm:grid" />}
        </div>

        {/* Controles */}
        <div className="flex shrink-0 flex-col items-center gap-1 sm:flex-1">
          <div className="flex items-center gap-1.5 sm:gap-3">
            <button
              type="button"
              onClick={prev}
              disabled={disabled}
              aria-label="Canción anterior"
              className="grid h-8 w-8 cursor-pointer place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg disabled:cursor-not-allowed disabled:opacity-30"
            >
              <SkipBack className="h-4 w-4 fill-current" />
            </button>

            <button
              type="button"
              onClick={toggle}
              disabled={disabled || !canPlay}
              aria-label={isPlaying ? "Pausar" : "Reproducir"}
              className="grid h-10 w-10 cursor-pointer place-items-center rounded-full bg-gradient-to-br from-accent to-accent-strong text-ink shadow-lg shadow-accent/25 transition hover:brightness-110 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none"
            >
              {isPlaying ? (
                <Pause className="h-4 w-4 fill-current" />
              ) : (
                <Play className="ml-0.5 h-4 w-4 fill-current" />
              )}
            </button>

            <button
              type="button"
              onClick={next}
              disabled={disabled}
              aria-label="Siguiente canción"
              className="grid h-8 w-8 cursor-pointer place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg disabled:cursor-not-allowed disabled:opacity-30"
            >
              <SkipForward className="h-4 w-4 fill-current" />
            </button>
          </div>

          <div className="hidden w-full max-w-md items-center gap-2 text-[11px] tabular-nums text-muted sm:flex">
            <span className="w-9 text-right">{formatDuration(progressMs)}</span>
            <input
              type="range"
              className="slider flex-1"
              min={0}
              max={Math.max(1, durationMs)}
              step={500}
              value={Math.min(progressMs, Math.max(1, durationMs))}
              onChange={(event) => seek(Number(event.target.value))}
              disabled={disabled}
              aria-label="Progreso de la canción"
              style={fillStyle(progressPercent)}
            />
            <span className="w-9">{formatDuration(durationMs)}</span>
          </div>
        </div>

        {/* Volumen */}
        <div className="hidden shrink-0 items-center justify-end gap-2 sm:flex sm:w-[30%]">
          <button
            type="button"
            onClick={toggleMute}
            aria-label={muted ? "Activar sonido" : "Silenciar"}
            className={cn(
              "grid h-8 w-8 cursor-pointer place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg",
              muted && "text-accent",
            )}
          >
            {muted || volume === 0 ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
          </button>
          <input
            type="range"
            className="slider w-24"
            min={0}
            max={1}
            step={0.01}
            value={muted ? 0 : volume}
            onChange={(event) => setVolume(Number(event.target.value))}
            aria-label="Volumen"
            style={fillStyle(volumePercent)}
          />
        </div>
      </div>
    </footer>
  );
}
