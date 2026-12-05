import { Link } from "react-router-dom";
import { LogoMark } from "@/components/ui/LogoMark";
import { cn } from "@/lib/cn";

export function Brand({ className }: { className?: string }) {
  return (
    <Link
      to="/"
      className={cn("group flex items-center gap-2.5 rounded-xl py-1 pr-1", className)}
      aria-label="UPSpotify, ir al inicio"
    >
      <LogoMark className="brand-glow h-9 w-9 transition-transform duration-300 ease-out group-hover:scale-[1.05]" />
      <span className="wordmark text-[0.7rem] leading-none sm:text-[0.72rem]">
        <span className="text-gradient">UP</span>
        <span className="text-fg/80">SPOTIFY</span>
      </span>
    </Link>
  );
}
