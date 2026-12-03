import { useState } from "react";
import { Music2 } from "lucide-react";
import { cn } from "@/lib/cn";
import { coverGradient } from "@/lib/cover";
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

  // Si el backend envía una portada rota o lenta, caemos al gradiente local.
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

  return (
    <div
      className={cn("relative shrink-0 overflow-hidden", SIZES[size], className)}
      style={{ backgroundImage: coverGradient(track.id) }}
      aria-hidden="true"
    >
      <Music2 className="absolute inset-0 m-auto h-1/3 w-1/3 text-white/30" />
      <div className="absolute inset-0 bg-gradient-to-t from-black/30 via-transparent to-white/10" />
    </div>
  );
}
