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
  const monogram = track.title.trim().charAt(0).toUpperCase();
  const showMonogram = (size === "fill" || size === "lg") && Boolean(monogram);

  return (
    <div
      className={cn(
        "@container relative shrink-0 overflow-hidden",
        SIZES[size],
        className,
      )}
      style={{ backgroundImage: coverGradient(track.id) }}
      aria-hidden="true"
    >
      <span className={cn("absolute inset-0", `cover-${motif}`)} />

      {/* Inicial editorial: distingue portadas generadas sin competir con el texto. */}
      {showMonogram && (
        <span className="absolute inset-0 grid place-items-center">
          <span className="serif-accent translate-y-[3%] text-[46cqw] leading-none text-white/[0.17]">
            {monogram}
          </span>
        </span>
      )}

      <span className="cover-grain absolute inset-0" />
      <span className="absolute inset-0 bg-gradient-to-t from-ink/80 via-ink/10 to-white/[0.07]" />
    </div>
  );
}
