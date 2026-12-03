import { ChevronDown, Pause, Play } from "lucide-react";
import { SimilarityMeter } from "@/components/recommendations/SimilarityMeter";
import { SimilarTracks } from "@/components/recommendations/SimilarTracks";
import { Cover } from "@/components/ui/Cover";
import { Equalizer } from "@/components/ui/Equalizer";
import { FavoriteButton } from "@/components/ui/FavoriteButton";
import { cn } from "@/lib/cn";
import { formatScore } from "@/lib/format";
import { usePlayerStore } from "@/store/playerStore";
import type { RankedTrack, Track } from "@/services/types";

type TrackRowProps = {
  ranked: RankedTrack;
  index: number;
  expanded: boolean;
  onToggle: () => void;
  related: RankedTrack[];
  queue: Track[];
};

export function TrackRow({ ranked, index, expanded, onToggle, related, queue }: TrackRowProps) {
  const { track, score } = ranked;
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);
  const playTrack = usePlayerStore((state) => state.playTrack);

  const isCurrent = current?.id === track.id;
  const relatedQueue = [track, ...related.map((item) => item.track)];

  return (
    <li
      className={cn(
        "group overflow-hidden rounded-xl border transition-colors",
        isCurrent
          ? "border-accent/40 bg-accent/[0.06]"
          : "border-transparent hover:bg-surface/60",
        expanded && "border-line/80 bg-surface/40",
      )}
    >
      <div className="flex items-center gap-3 px-2 py-2 sm:px-3">
        <span className="w-6 shrink-0 text-center text-xs tabular-nums text-muted">
          {isCurrent && isPlaying ? <Equalizer className="mx-auto text-accent" /> : index + 1}
        </span>

        <button
          type="button"
          onClick={() => playTrack(track, queue)}
          aria-label={isCurrent && isPlaying ? `Pausar ${track.title}` : `Reproducir ${track.title}`}
          className="relative shrink-0 cursor-pointer overflow-hidden rounded-lg"
        >
          <Cover track={track} size="md" />
          <span
            className={cn(
              "absolute inset-0 grid place-items-center bg-ink/65 text-fg opacity-0 transition group-hover:opacity-100",
              isCurrent && "opacity-100",
            )}
          >
            {isCurrent && isPlaying ? (
              <Pause className="h-4 w-4 fill-current" />
            ) : (
              <Play className="h-4 w-4 fill-current" />
            )}
          </span>
        </button>

        <div className="min-w-0 flex-1">
          <p className={cn("truncate text-sm font-medium", isCurrent ? "text-accent" : "text-fg")}>
            {track.title}
          </p>
          <p className="truncate text-xs text-muted">
            {track.artist}
            {track.album && <span className="hidden sm:inline"> · {track.album}</span>}
            {!track.previewUrl && <span className="text-muted/70"> · sin audio</span>}
          </p>
        </div>

        <SimilarityMeter value={score} className="hidden sm:flex" />
        <span className="hidden w-9 text-right text-xs font-semibold tabular-nums text-accent sm:inline">
          {formatScore(score)}
        </span>
        <span className="text-[11px] font-semibold tabular-nums text-accent sm:hidden">
          {formatScore(score)}
        </span>

        <FavoriteButton track={track} className="hidden sm:grid" />

        <button
          type="button"
          onClick={onToggle}
          aria-expanded={expanded}
          aria-label={expanded ? "Ocultar similares" : "Ver similares"}
          className={cn(
            "grid h-8 w-8 shrink-0 cursor-pointer place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg",
            expanded && "bg-elevated text-fg",
          )}
        >
          <ChevronDown className={cn("h-4 w-4 transition-transform", expanded && "rotate-180")} />
        </button>
      </div>

      {expanded && <SimilarTracks seed={track} tracks={related} queue={relatedQueue} />}
    </li>
  );
}
