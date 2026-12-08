import { ChevronDown, Pause, Play, Sparkles, VolumeX } from "lucide-react";
import { SimilarTracks } from "@/components/recommendations/SimilarTracks";
import { Button } from "@/components/ui/Button";
import { Cover } from "@/components/ui/Cover";
import { Equalizer } from "@/components/ui/Equalizer";
import { FavoriteButton } from "@/components/ui/FavoriteButton";
import { cn } from "@/lib/cn";
import { formatScore } from "@/lib/format";
import { detectMatchSource, highlightLine } from "@/lib/highlight";
import type { RankedTrack, Track } from "@/services/types";
import { usePlayerStore } from "@/store/playerStore";

type HeroMatchCardProps = {
  ranked: RankedTrack;
  query: string;
  isSemanticModel?: boolean;
  expanded: boolean;
  onToggle: () => void;
  related: RankedTrack[];
  queue: Track[];
};

function SimilarityRing({ score }: { score: number }) {
  const clamped = Math.max(0, Math.min(1, score));
  const radius = 28;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - clamped);

  return (
    <div className="relative grid h-20 w-20 shrink-0 place-items-center">
      <svg className="h-20 w-20 -rotate-90" viewBox="0 0 68 68" aria-hidden="true">
        <circle
          cx="34"
          cy="34"
          r={radius}
          fill="none"
          stroke="var(--color-track)"
          strokeWidth="5"
        />
        <circle
          cx="34"
          cy="34"
          r={radius}
          fill="none"
          stroke="url(#hero-score-grad)"
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className="transition-[stroke-dashoffset] duration-700 ease-out"
        />
        <defs>
          <linearGradient id="hero-score-grad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--color-highlight)" />
            <stop offset="55%" stopColor="var(--color-accent)" />
            <stop offset="100%" stopColor="var(--color-accent-strong)" />
          </linearGradient>
        </defs>
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display text-sm font-bold tabular-nums text-fg">
          {formatScore(clamped)}
        </span>
        <span className="text-[9px] uppercase tracking-[0.14em] text-muted">afinidad</span>
      </div>
    </div>
  );
}

export function HeroMatchCard({
  ranked,
  query,
  isSemanticModel = false,
  expanded,
  onToggle,
  related,
  queue,
}: HeroMatchCardProps) {
  const { track, score, snippet } = ranked;
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);
  const playTrack = usePlayerStore((state) => state.playTrack);

  const isCurrent = current?.id === track.id;
  const relatedQueue = [track, ...related.map((item) => item.track)];
  const snippetLines = snippet ? snippet.split("\n").filter((l) => l.trim()).slice(0, 3) : [];
  const matchSource = detectMatchSource(track.title, track.artist, snippet, query, isSemanticModel);

  return (
    <section className="reveal-up relative isolate overflow-hidden rounded-2xl border border-accent/40 bg-surface/85 shadow-xl shadow-ink/20">
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <div className="absolute -left-20 -top-24 h-60 w-60 rounded-full bg-accent/15 blur-[90px]" />
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-accent/60 to-transparent" />
      </div>

      <div className="relative p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-accent/40 bg-accent/15 px-2.5 py-0.5 text-[11px] font-semibold text-accent">
              <Sparkles className="h-3 w-3" />
              #1 · Mejor coincidencia
            </span>
            {matchSource && (
              <span className="rounded-full border border-accent/30 bg-accent/10 px-2.5 py-0.5 text-[11px] font-medium text-fg">
                Coincide en: {matchSource}
              </span>
            )}
            {track.genres.slice(0, 2).map((g) => (
              <span
                key={g}
                className="rounded-full border border-line/80 bg-elevated/80 px-2.5 py-0.5 text-[11px] capitalize text-muted"
              >
                {g}
              </span>
            ))}
            {!track.previewUrl && (
              <span className="inline-flex items-center gap-1 rounded-full border border-line/80 bg-ink/60 px-2 py-0.5 text-[11px] text-muted">
                <VolumeX className="h-3 w-3" />
                Sin preview
              </span>
            )}
          </div>

          <FavoriteButton track={track} />
        </div>

        <div className="mt-4 flex flex-col gap-5 sm:flex-row sm:items-center">
          <button
            type="button"
            onClick={() => playTrack(track, queue)}
            aria-label={isCurrent && isPlaying ? `Pausar ${track.title}` : `Reproducir ${track.title}`}
            className="group relative h-28 w-28 shrink-0 cursor-pointer overflow-hidden rounded-2xl shadow-xl shadow-black/30 sm:h-32 sm:w-32"
          >
            <Cover track={track} size="fill" />
            <span
              className={cn(
                "absolute inset-0 grid place-items-center bg-ink/55 text-fg opacity-0 transition group-hover:opacity-100",
                isCurrent && "opacity-100",
              )}
            >
              {isCurrent && isPlaying ? (
                <Pause className="h-7 w-7 fill-current" />
              ) : (
                <Play className="h-7 w-7 translate-x-0.5 fill-current" />
              )}
            </span>
          </button>

          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              {isCurrent && isPlaying && <Equalizer className="h-3.5 text-accent" />}
              <h2 className="truncate font-display text-xl font-bold tracking-tight text-fg sm:text-2xl">
                {highlightLine(track.title, query, { includeStopwords: true }).map((seg, i) =>
                  seg.match ? (
                    <mark key={i} className="rounded bg-accent/20 px-0.5 text-fg">
                      {seg.text}
                    </mark>
                  ) : (
                    <span key={i}>{seg.text}</span>
                  ),
                )}
              </h2>
            </div>
            <p className="mt-1 truncate text-sm text-muted">
              {track.artist}
              {track.album && <span className="text-muted/80"> · {track.album}</span>}
              {track.year && <span className="text-muted/80"> · {track.year}</span>}
            </p>

            {snippetLines.length > 0 && (
              <blockquote className="mt-3 rounded-xl border-l-2 border-accent bg-elevated/60 px-3.5 py-2.5 text-xs leading-relaxed text-muted">
                {snippetLines.map((line, i) => (
                  <p key={i} className="truncate sm:whitespace-normal">
                    {highlightLine(line, query).map((seg, j) =>
                      seg.match ? (
                        <mark
                          key={j}
                          className="rounded bg-accent/20 px-0.5 font-semibold text-fg"
                        >
                          {seg.text}
                        </mark>
                      ) : (
                        <span key={j}>{seg.text}</span>
                      ),
                    )}
                  </p>
                ))}
              </blockquote>
            )}

            <div className="mt-4 flex flex-wrap items-center gap-2.5">
              <Button size="md" onClick={() => playTrack(track, queue)}>
                {isCurrent && isPlaying ? (
                  <>
                    <Pause className="h-3.5 w-3.5 fill-current" />
                    Pausar
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5 fill-current" />
                    Escuchar preview
                  </>
                )}
              </Button>

              {related.length > 0 && (
                <Button variant="outline" size="md" onClick={onToggle}>
                  <span>{expanded ? "Ocultar" : `Ver ${related.length} recomendaciones`}</span>
                  <ChevronDown
                    className={cn("h-3.5 w-3.5 transition-transform", expanded && "rotate-180")}
                  />
                </Button>
              )}
            </div>
          </div>

          <div className="hidden sm:block">
            <SimilarityRing score={score} />
          </div>
        </div>
      </div>

      {expanded && related.length > 0 && (
        <SimilarTracks seed={track} tracks={related} queue={relatedQueue} />
      )}
    </section>
  );
}
