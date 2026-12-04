import { Link } from "react-router-dom";
import { Music2 } from "lucide-react";
import { cn } from "@/lib/cn";

export function Brand({ className }: { className?: string }) {
  return (
    <Link
      to="/"
      className={cn("flex items-center gap-2.5 rounded-xl px-1 py-1", className)}
      aria-label="UPSpotify, ir al inicio"
    >
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-accent to-accent-soft text-ink shadow-lg shadow-accent/20">
        <Music2 className="h-4 w-4" />
      </span>
      <span className="font-display text-lg font-bold tracking-tight">
        <span className="text-accent">UP</span>
        <span className="text-fg">Spotify</span>
      </span>
    </Link>
  );
}
