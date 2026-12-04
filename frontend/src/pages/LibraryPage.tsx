import { Link } from "react-router-dom";
import { Heart, Play, Search, Trash2 } from "lucide-react";
import { Cover } from "@/components/ui/Cover";
import { Equalizer } from "@/components/ui/Equalizer";
import { FavoriteButton } from "@/components/ui/FavoriteButton";
import { cn } from "@/lib/cn";
import { useLibraryStore } from "@/store/libraryStore";
import { usePlayerStore } from "@/store/playerStore";

export function LibraryPage() {
  const tracks = useLibraryStore((state) => state.tracks);
  const clear = useLibraryStore((state) => state.clear);
  const playTrack = usePlayerStore((state) => state.playTrack);
  const current = usePlayerStore((state) => state.current);
  const isPlaying = usePlayerStore((state) => state.isPlaying);

  const list = Object.values(tracks);

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.22em] text-accent">Tu biblioteca</p>
          <h1 className="mt-1.5 font-display text-2xl font-bold sm:text-3xl">Favoritos</h1>
          <p className="mt-2 text-sm text-muted">
            {list.length === 0
              ? "Todavía no guardaste ninguna canción."
              : `${list.length} ${list.length === 1 ? "canción guardada" : "canciones guardadas"} en este dispositivo.`}
          </p>
        </div>

        {list.length > 0 && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => playTrack(list[0], list)}
              className="flex cursor-pointer items-center gap-2 rounded-xl bg-gradient-to-br from-accent to-accent-strong px-4 py-2.5 text-sm font-semibold text-ink shadow-lg shadow-accent/20 transition hover:brightness-110 active:scale-95"
            >
              <Play className="h-4 w-4 fill-current" />
              Reproducir todo
            </button>
            <button
              type="button"
              onClick={clear}
              aria-label="Vaciar favoritos"
              className="grid h-10 w-10 cursor-pointer place-items-center rounded-xl border border-line text-muted transition hover:border-red-400/40 hover:text-red-300"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {list.length === 0 ? (
        <div className="mt-10 flex flex-col items-center rounded-2xl border border-dashed border-line/80 bg-surface/30 px-6 py-14 text-center">
          <div className="grid h-14 w-14 place-items-center rounded-2xl border border-line bg-surface text-muted">
            <Heart className="h-5 w-5" />
          </div>
          <p className="mt-4 font-display text-base font-semibold">Tu lista está vacía</p>
          <p className="mt-1 max-w-sm text-xs leading-relaxed text-muted">
            Toca el corazón en cualquier canción para guardarla acá. Se queda en tu navegador.
          </p>
          <Link
            to="/search"
            className="mt-5 inline-flex items-center gap-2 rounded-lg border border-line bg-elevated px-3 py-2 text-xs font-medium transition hover:border-accent/50"
          >
            <Search className="h-3.5 w-3.5" />
            Buscar canciones
          </Link>
        </div>
      ) : (
        <ul className="mt-6 space-y-1.5">
          {list.map((track, index) => {
            const isCurrent = current?.id === track.id;
            return (
              <li
                key={track.id}
                className={cn(
                  "group flex items-center gap-3 rounded-xl border px-2 py-2 transition",
                  isCurrent
                    ? "border-accent/40 bg-accent/[0.06]"
                    : "border-transparent hover:bg-surface/60",
                )}
              >
                <span className="w-5 text-center text-xs tabular-nums text-muted">
                  {isCurrent && isPlaying ? <Equalizer className="mx-auto text-accent" /> : index + 1}
                </span>
                <button
                  type="button"
                  onClick={() => playTrack(track, list)}
                  aria-label={`Reproducir ${track.title}`}
                  className="relative shrink-0 cursor-pointer overflow-hidden rounded-lg"
                >
                  <Cover track={track} size="md" />
                  <span className="absolute inset-0 grid place-items-center bg-ink/65 text-fg opacity-0 transition group-hover:opacity-100">
                    <Play className="h-4 w-4 fill-current" />
                  </span>
                </button>
                <div className="min-w-0 flex-1">
                  <p className={cn("truncate text-sm font-medium", isCurrent ? "text-accent" : "text-fg")}>
                    {track.title}
                  </p>
                  <p className="truncate text-xs text-muted">
                    {track.artist}
                    {track.album && <span className="hidden sm:inline"> · {track.album}</span>}
                  </p>
                </div>
                <span className="hidden rounded-full border border-line/70 bg-surface/60 px-2 py-0.5 text-[10px] uppercase tracking-wide text-muted sm:inline">
                  {track.genres[0]}
                </span>
                <FavoriteButton track={track} />
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
