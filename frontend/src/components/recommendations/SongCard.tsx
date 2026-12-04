import { Play } from "lucide-react";
import { Cover } from "@/components/ui/Cover";
import { Equalizer } from "@/components/ui/Equalizer";
import { cn } from "@/lib/cn";
import { usePlayerStore } from "@/store/playerStore";
import type { Track } from "@/services/types";

type SongCardProps = {
  track: Track;
  queue: Track[];
  className?: string;
};

export function SongCard({ track, queue, className }: SongCardProps) {
  const playTrack = usePlayerStore((state) => state.playTrack);
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);
  const isCurrent = current?.id === track.id;

  return (
    <button
      type="button"
      onClick={() => playTrack(track, queue)}
      aria-label={`Reproducir ${track.title} de ${track.artist}`}
      className={cn(
        "group relative cursor-pointer rounded-2xl border border-line/70 bg-surface/70 p-2.5 text-left transition duration-200",
        "hover:-translate-y-0.5 hover:border-accent/40 hover:bg-elevated/80",
        isCurrent && "border-accent/50 bg-elevated/80",
        className,
      )}
    >
      <div className="relative aspect-square w-full overflow-hidden rounded-xl">
        <Cover
          track={track}
          size="fill"
          className="rounded-xl transition-transform duration-300 ease-out group-hover:scale-[1.03]"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-ink/70 via-transparent to-transparent" />
        <span
          className={cn(
            "absolute bottom-2 right-2 grid h-10 w-10 place-items-center rounded-full bg-gradient-to-br from-accent to-accent-soft text-ink shadow-lg shadow-accent/30 transition duration-200",
            "translate-y-1 opacity-0 group-hover:translate-y-0 group-hover:opacity-100",
            isCurrent && "translate-y-0 opacity-100",
          )}
        >
          {isCurrent && isPlaying ? (
            <Equalizer className="text-ink" />
          ) : (
            <Play className="h-4 w-4 fill-current" />
          )}
        </span>
      </div>
      <p className="mt-3 truncate font-display text-sm font-semibold text-fg">{track.title}</p>
      <p className="mt-0.5 truncate text-xs text-muted">{track.artist}</p>
    </button>
  );
}
