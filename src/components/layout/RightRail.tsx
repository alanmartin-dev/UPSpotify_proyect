import { Disc3 } from "lucide-react";
import { Cover } from "@/components/ui/Cover";
import { Equalizer } from "@/components/ui/Equalizer";
import { cn } from "@/lib/cn";
import { coverGlow } from "@/lib/cover";
import { usePlayerStore } from "@/store/playerStore";

function NowPlaying() {
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);

  if (!current) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center px-4 py-10 text-center">
        <div className="grid h-16 w-16 place-items-center rounded-2xl border border-line bg-surface text-muted">
          <Disc3 className="h-6 w-6" />
        </div>
        <p className="mt-4 font-display text-sm font-semibold">Nada sonando</p>
        <p className="mt-1 max-w-[15rem] text-xs leading-relaxed text-muted">
          Elige una recomendación y su portada aparecerá aquí.
        </p>
      </div>
    );
  }

  return (
    <div>
      <p className="flex items-center gap-2 text-[11px] uppercase tracking-[0.22em] text-muted">
        <Equalizer className={cn("text-accent", !isPlaying && "opacity-40")} />
        Sonando ahora
      </p>

      <div className="relative mt-4">
        <div
          className="absolute -inset-5 rounded-full blur-3xl"
          style={{ background: coverGlow(current.id) }}
          aria-hidden="true"
        />
        <div className="relative aspect-square w-full overflow-hidden rounded-2xl border border-white/10 shadow-2xl shadow-black/50">
          <Cover track={current} size="fill" />
        </div>
      </div>

      <h2 className="mt-4 font-display text-lg font-semibold leading-tight">{current.title}</h2>
      <p className="mt-1 text-sm text-muted">{current.artist}</p>

      <div className="mt-3 flex flex-wrap gap-1.5">
        {current.genres.map((genre) => (
          <span
            key={genre}
            className="rounded-full border border-line/80 bg-surface/60 px-2 py-0.5 text-[11px] text-muted"
          >
            {genre}
          </span>
        ))}
      </div>
    </div>
  );
}

function QueueList() {
  const queue = usePlayerStore((state) => state.queue);
  const current = usePlayerStore((state) => state.current);
  const playTrack = usePlayerStore((state) => state.playTrack);

  if (!queue.length) return null;

  return (
    <div className="mt-6">
      <div className="flex items-center justify-between">
        <p className="text-[11px] uppercase tracking-[0.22em] text-muted">Cola</p>
        <span className="text-[11px] text-muted">{queue.length}</span>
      </div>
      <ul className="mt-2 space-y-0.5">
        {queue.map((track, index) => {
          const isCurrent = current?.id === track.id;
          return (
            <li key={track.id}>
              <button
                type="button"
                onClick={() => playTrack(track, queue)}
                className={cn(
                  "flex w-full cursor-pointer items-center gap-2 rounded-lg px-1.5 py-1.5 text-left transition",
                  isCurrent ? "bg-accent/10" : "hover:bg-elevated",
                )}
              >
                <span className="w-4 text-center text-[10px] tabular-nums text-muted">
                  {isCurrent ? <Equalizer className="ml-0.5 h-3 text-accent" /> : index + 1}
                </span>
                <Cover track={track} size="sm" className="h-8 w-8 rounded-md" />
                <span className="min-w-0 flex-1">
                  <span
                    className={cn(
                      "block truncate text-xs font-medium",
                      isCurrent ? "text-accent" : "text-fg",
                    )}
                  >
                    {track.title}
                  </span>
                  <span className="block truncate text-[11px] text-muted">{track.artist}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function RightRail() {
  return (
    <aside className="hidden w-80 shrink-0 border-l border-line/70 bg-surface/30 xl:flex xl:flex-col">
      <div className="scroll-thin flex h-full flex-col overflow-y-auto p-5">
        <NowPlaying />
        <QueueList />
      </div>
    </aside>
  );
}
