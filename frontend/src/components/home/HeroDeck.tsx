import { Play } from "lucide-react";
import { Cover } from "@/components/ui/Cover";
import { cn } from "@/lib/cn";
import type { Track } from "@/services/types";

type HeroDeckProps = {
  tracks: Track[];
  className?: string;
};

/**
 * Tres portadas reales del catálogo abanicadas: la ilustración del hero es el
 * propio producto, no un mockup. Decorativo: la interacción vive en el buscador.
 */
export function HeroDeck({ tracks, className }: HeroDeckProps) {
  const [left, center, right] = tracks;
  if (!left || !center || !right) return null;

  return (
    <div
      className={cn("group relative mx-auto h-[23rem] w-full max-w-[24rem]", className)}
      aria-hidden="true"
    >
      <div className="absolute left-1/2 top-1/2 h-64 w-64 -translate-x-1/2 -translate-y-1/2 rounded-full bg-accent/20 blur-[90px]" />
      <div className="absolute inset-x-8 bottom-8 h-20 rounded-full bg-accent-soft/20 blur-3xl" />

      <DeckCard
        track={right}
        className="z-10 left-1/2 top-1/2 ml-[22px] -mt-[66px] w-36 rotate-[11deg] group-hover:ml-[30px] group-hover:rotate-[14deg]"
      />
      <DeckCard
        track={left}
        className="z-10 left-1/2 top-1/2 -ml-[166px] -mt-[66px] w-36 -rotate-[11deg] group-hover:-ml-[174px] group-hover:-rotate-[14deg]"
      />
      <DeckCard
        track={center}
        featured
        className="z-20 left-1/2 top-1/2 -ml-[104px] -mt-[104px] w-52 group-hover:-mt-[108px]"
      />
    </div>
  );
}

function DeckCard({
  track,
  featured = false,
  className,
}: {
  track: Track;
  featured?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "absolute aspect-square overflow-hidden rounded-2xl border border-line/60 shadow-2xl shadow-ink/60 ring-1 ring-white/[0.05] transition-all duration-500 ease-out",
        featured && "ring-accent/30",
        className,
      )}
    >
      <Cover track={track} size="fill" className="rounded-none" />
      <div className="absolute inset-0 bg-gradient-to-t from-ink/90 via-ink/15 to-transparent" />

      <div className="absolute inset-x-3 bottom-3">
        {featured && (
          <>
            <p className="truncate font-display text-xs font-semibold text-fg">{track.title}</p>
            <p className="truncate text-[10px] text-muted">{track.artist}</p>
          </>
        )}
      </div>

      {featured && (
        <span className="absolute bottom-3 right-3 grid h-9 w-9 place-items-center rounded-full bg-gradient-to-br from-accent to-accent-soft text-ink shadow-lg shadow-ink/40 ring-1 ring-ink/15">
          <Play className="ml-0.5 h-4 w-4 fill-current" />
        </span>
      )}
    </div>
  );
}
