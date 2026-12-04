import { Heart } from "lucide-react";
import { cn } from "@/lib/cn";
import { useLibraryStore } from "@/store/libraryStore";
import type { Track } from "@/services/types";

type FavoriteButtonProps = {
  track: Track;
  className?: string;
};

export function FavoriteButton({ track, className }: FavoriteButtonProps) {
  const liked = useLibraryStore((state) => Boolean(state.tracks[track.id]));
  const toggle = useLibraryStore((state) => state.toggle);

  return (
    <button
      type="button"
      aria-pressed={liked}
      aria-label={liked ? `Quitar ${track.title} de favoritos` : `Guardar ${track.title} en favoritos`}
      onClick={(event) => {
        event.stopPropagation();
        toggle(track);
      }}
      className={cn(
        "grid h-8 w-8 shrink-0 place-items-center rounded-full text-muted transition hover:bg-elevated hover:text-fg",
        liked && "text-signal hover:bg-signal/10 hover:text-signal",
        className,
      )}
    >
      <Heart className={cn("h-4 w-4", liked && "fill-current")} />
    </button>
  );
}
