import { Cover } from "@/components/ui/Cover";
import { cn } from "@/lib/cn";
import { formatScore } from "@/lib/format";
import { usePlayerStore } from "@/store/playerStore";
import type { RankedTrack, Track } from "@/services/types";

type SimilarTracksProps = {
  seed: Track;
  tracks: RankedTrack[];
  queue: Track[];
};

export function SimilarTracks({ seed, tracks, queue }: SimilarTracksProps) {
  const playTrack = usePlayerStore((state) => state.playTrack);
  const current = usePlayerStore((state) => state.current);

  return (
    <div className="reveal-up border-t border-line/60 px-3 pb-3 pt-2.5 sm:px-4">
      <p className="mb-2 text-[11px] uppercase tracking-[0.18em] text-muted">
        Porque te gustó <span className="normal-case tracking-normal text-accent">{seed.title}</span>
      </p>
      <div className="grid gap-2 sm:grid-cols-3">
        {tracks.map(({ track, score }) => {
          const isCurrent = current?.id === track.id;
          return (
            <button
              key={track.id}
              type="button"
              onClick={() => playTrack(track, queue)}
              className={cn(
                "group/card flex cursor-pointer items-center gap-2 rounded-lg border p-2 text-left transition",
                isCurrent
                  ? "border-accent/40 bg-accent/10"
                  : "border-line/60 bg-ink/40 hover:border-accent/40 hover:bg-elevated",
              )}
            >
              <Cover track={track} size="sm" />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-xs font-medium text-fg">{track.title}</span>
                <span className="block truncate text-[11px] text-muted">{track.artist}</span>
              </span>
              <span className="text-[11px] font-semibold tabular-nums text-accent">
                {formatScore(score)}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
