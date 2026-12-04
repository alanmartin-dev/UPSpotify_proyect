import { useState } from "react";
import { cn } from "@/lib/cn";
import { coverGradient, coverRecipe } from "@/lib/cover";
import type { Track } from "@/services/types";

const SIZES = {
  sm: "h-10 w-10 rounded-md",
  md: "h-12 w-12 rounded-lg",
  lg: "h-16 w-16 rounded-xl",
  fill: "h-full w-full rounded-2xl",
} as const;

type CoverProps = {
  track: Track;
  size?: keyof typeof SIZES;
  className?: string;
};

export function Cover({ track, size = "md", className }: CoverProps) {
  const [failed, setFailed] = useState(false);

  // Si el backend envía una portada rota o lenta, caemos al degradado local.
  if (track.coverUrl && !failed) {
    return (
      <img
        src={track.coverUrl}
        alt={`Portada de ${track.title}`}
        loading="lazy"
        onError={() => setFailed(true)}
        className={cn("shrink-0 object-cover", SIZES[size], className)}
      />
    );
  }

  const { motif } = coverRecipe(track.id);

  return (
    <div
      className={cn("relative shrink-0 overflow-hidden", SIZES[size], className)}
      style={{ backgroundImage: coverGradient(track.id) }}
      aria-hidden="true"
    >
      <span className={cn("absolute inset-0", `cover-${motif}`)} />
      <span className="cover-grain absolute inset-0" />
      <span className="absolute inset-0 bg-gradient-to-t from-black/45 via-transparent to-white/10" />
    </div>
  );
}
