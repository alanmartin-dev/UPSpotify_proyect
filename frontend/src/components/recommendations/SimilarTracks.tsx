import { GitBranch, Pause, Play } from "lucide-react";
import { Cover } from "@/components/ui/Cover";
import { Equalizer } from "@/components/ui/Equalizer";
import { cn } from "@/lib/cn";
import { formatScore } from "@/lib/format";
import type { RankedTrack, Track } from "@/services/types";
import { usePlayerStore } from "@/store/playerStore";

type SimilarTracksProps = {
  seed: Track;
  tracks: RankedTrack[];
  queue: Track[];
};

export function SimilarTracks({ seed, tracks, queue }: SimilarTracksProps) {
  const playTrack = usePlayerStore((state) => state.playTrack);
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);

  return (
    <div className="reveal-up border-t border-line/60 bg-ink/35 px-3 pb-4 pt-3 sm:px-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-[0.16em] text-muted">
          <GitBranch className="h-3.5 w-3.5 text-accent-soft" />
          Conexiones de{" "}
          <span className="normal-case tracking-normal font-semibold text-highlight">
            {seed.title}
          </span>
        </p>
        <span className="text-[11px] text-muted/70">Fuera del top 10 · sin repetirse</span>
      </div>

      {/* Línea conectora sutil en desktop */}
      <div className="relative">
        <div
          className="pointer-events-none absolute left-6 right-6 top-0 hidden h-px bg-gradient-to-r from-accent/40 via-accent-soft/40 to-accent/40 sm:block"
          aria-hidden="true"
        />

        <div className="grid gap-2.5 pt-1 sm:grid-cols-3 sm:pt-3">
          {tracks.map(({ track, score }, idx) => {
            const isCurrent = current?.id === track.id;
            const pct = Math.max(6, Math.round(score * 100));
            return (
              <button
                key={track.id}
                type="button"
                onClick={() => playTrack(track, queue)}
                style={{ animationDelay: `${idx * 45}ms` }}
                className={cn(
                  "reveal-up group/card relative flex cursor-pointer flex-col gap-2.5 rounded-xl border p-3 text-left transition",
                  isCurrent
                    ? "border-accent/50 bg-accent/10 shadow-lg shadow-accent/10"
                    : "border-line/70 bg-surface/65 hover:border-accent/45 hover:bg-elevated/90",
                )}
              >
                {/* Nodo conector superior en desktop */}
                <span
                  className="pointer-events-none absolute -top-3 left-1/2 hidden h-3 w-px -translate-x-1/2 bg-accent/40 sm:block"
                  aria-hidden="true"
                />

                <div className="flex items-center gap-2.5">
                  <div className="relative shrink-0 overflow-hidden rounded-lg">
                    <Cover track={track} size="sm" />
                    <span
                      className={cn(
                        "absolute inset-0 grid place-items-center bg-ink/60 text-fg opacity-0 transition group-hover/card:opacity-100",
                        isCurrent && "opacity-100",
                      )}
                    >
                      {isCurrent && isPlaying ? (
                        <Pause className="h-3.5 w-3.5 fill-current" />
                      ) : (
                        <Play className="h-3.5 w-3.5 fill-current" />
                      )}
                    </span>
                  </div>

                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1.5">
                      {isCurrent && isPlaying && <Equalizer className="h-2.5 shrink-0 text-accent" />}
                      <span className="block truncate text-xs font-semibold text-fg">
                        {track.title}
                      </span>
                    </span>
                    <span className="block truncate text-[11px] text-muted">{track.artist}</span>
                  </span>
                </div>

                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    {track.genres[0] && (
                      <span className="rounded-full border border-line/80 bg-ink/50 px-2 py-0.5 text-[10px] capitalize text-muted">
                        {track.genres[0]}
                      </span>
                    )}
                    {!track.previewUrl && (
                      <span className="text-[10px] text-muted/60">sin audio</span>
                    )}
                  </div>
                  <span className="text-[11px] font-semibold tabular-nums text-accent">
                    {formatScore(score)}
                  </span>
                </div>

                <div className="h-1 w-full overflow-hidden rounded-full bg-track/80">
                  <div
                    className="similarity-fill h-full rounded-full bg-gradient-to-r from-accent to-accent-soft"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
