import { Link } from "react-router-dom";
import { LogoMark } from "@/components/ui/LogoMark";
import { cn } from "@/lib/cn";

export function Brand({ className }: { className?: string }) {
  return (
    <Link
      to="/"
      className={cn("flex items-center gap-2.5 rounded-xl px-1 py-1", className)}
      aria-label="UPSpotify, ir al inicio"
    >
      <LogoMark className="h-9 w-9 shadow-lg shadow-accent/20" />
      <span className="font-display text-[1.08rem] font-bold leading-none tracking-[-0.015em]">
        <span className="text-gradient">UP</span>
        <span className="text-fg">Spotify</span>
      </span>
    </Link>
  );
}
