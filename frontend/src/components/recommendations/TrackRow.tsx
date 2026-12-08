import { ChevronDown, Pause, Play } from "lucide-react";
import { SimilarityMeter } from "@/components/recommendations/SimilarityMeter";
import { SimilarTracks } from "@/components/recommendations/SimilarTracks";
import { Cover } from "@/components/ui/Cover";
import { Button } from "@/components/ui/Button";
import { Equalizer } from "@/components/ui/Equalizer";
import { FavoriteButton } from "@/components/ui/FavoriteButton";
import { cn } from "@/lib/cn";
import { formatScore } from "@/lib/format";
import { detectMatchSource, highlightLine } from "@/lib/highlight";
import { usePlayerStore } from "@/store/playerStore";
import type { RankedTrack, Track } from "@/services/types";

type TrackRowProps = {
  ranked: RankedTrack;
  index: number;
  query?: string;
  isSemanticModel?: boolean;
  expanded: boolean;
  onToggle: () => void;
  related: RankedTrack[];
  queue: Track[];
};

export function TrackRow({
  ranked,
  index,
  query = "",
  isSemanticModel = false,
  expanded,
  onToggle,
  related,
  queue,
}: TrackRowProps) {
  const { track, score, snippet } = ranked;
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);
  const playTrack = usePlayerStore((state) => state.playTrack);

  const isCurrent = current?.id === track.id;
  const relatedQueue = [track, ...related.map((item) => item.track)];
  const previewLine = snippet?.split("\n").find((line) => line.trim()) ?? "";
  const matchSource = query
    ? detectMatchSource(track.title, track.artist, snippet, query, isSemanticModel)
    : null;

  return (
    <li
      style={{ animationDelay: `${Math.min(index, 8) * 35}ms` }}
      className={cn(
        "reveal-up group overflow-hidden rounded-xl border transition-colors",
        isCurrent
          ? "border-accent/35 bg-accent/[0.05]"
          : "border-transparent hover:border-line/40 hover:bg-surface/45",
        expanded && "border-line/60 bg-surface/35",
      )}
    >
      <div className="flex items-center gap-2 px-2 py-2 sm:gap-3 sm:px-3">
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
          <div className="flex items-center gap-2">
            <p className={cn("truncate text-sm font-medium", isCurrent ? "text-accent" : "text-fg")}>
              {highlightLine(track.title, query, { includeStopwords: true }).map((seg, i) =>
                seg.match ? (
                  <mark key={i} className="rounded bg-accent/20 px-0.5 text-fg">
                    {seg.text}
                  </mark>
                ) : (
                  <span key={i}>{seg.text}</span>
                ),
              )}
            </p>
            {matchSource && (
              <span className="hidden shrink-0 rounded-full border border-accent/30 bg-accent/10 px-2 py-0.5 text-[10px] font-medium text-accent sm:inline">
                {matchSource}
              </span>
            )}
            {track.genres[0] && (
              <span className="hidden shrink-0 rounded-full border border-line/70 bg-elevated/60 px-2 py-0.5 text-[10px] capitalize text-muted md:inline">
                {track.genres[0]}
              </span>
            )}
          </div>
          <p className="truncate text-xs text-muted">
            {track.artist}
            {track.album && <span className="hidden sm:inline"> · {track.album}</span>}
            {!track.previewUrl && <span className="text-muted/70"> · sin preview</span>}
          </p>
          {previewLine && (
            <p className="mt-1 truncate text-[11px] italic text-muted/85">
              “
              {highlightLine(previewLine, query).map((seg, j) =>
                seg.match ? (
                  <span key={j} className="not-italic font-semibold text-fg">
                    {seg.text}
                  </span>
                ) : (
                  <span key={j}>{seg.text}</span>
                ),
              )}
              ”
            </p>
          )}
        </div>

        <SimilarityMeter value={score} className="hidden sm:flex" />
        <span className="hidden w-9 text-right text-xs font-semibold tabular-nums text-accent sm:inline">
          {formatScore(score)}
        </span>
        <span className="text-[11px] font-semibold tabular-nums text-accent sm:hidden">
          {formatScore(score)}
        </span>

        <FavoriteButton track={track} />

        <Button
          variant="ghost"
          size="icon"
          onClick={onToggle}
          aria-expanded={expanded}
          aria-label={expanded ? "Ocultar similares" : "Ver similares"}
          className={cn("shrink-0", expanded && "bg-elevated text-fg")}
        >
          <ChevronDown className={cn("h-4 w-4 transition-transform", expanded && "rotate-180")} />
        </Button>
      </div>

      {expanded && <SimilarTracks seed={track} tracks={related} queue={relatedQueue} />}
    </li>
  );
}
