import { NavLink } from "react-router-dom";
import { Heart, Home, Search } from "lucide-react";
import { Brand } from "@/components/layout/Brand";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { ShareQr } from "@/components/ui/ShareQr";
import { cn } from "@/lib/cn";
import { useLibraryStore } from "@/store/libraryStore";

const NAV_ITEMS = [
  { to: "/", label: "Inicio", icon: Home, end: true },
  { to: "/search", label: "Buscar", icon: Search, end: false },
  { to: "/library", label: "Favoritos", icon: Heart, end: false },
];

export function Sidebar() {
  const likedCount = useLibraryStore((state) => Object.keys(state.tracks).length);

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-line/50 bg-surface/30 px-3 py-5 lg:flex xl:w-64">
      <Brand />

      <p className="mt-8 px-3 text-[10px] font-semibold uppercase tracking-[0.22em] text-muted/60">
        Navegar
      </p>

      <nav className="mt-2 space-y-1" aria-label="Navegación principal">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                "relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition",
                isActive
                  ? "bg-accent/10 text-accent"
                  : "text-muted hover:bg-elevated/70 hover:text-fg",
              )
            }
          >
            {({ isActive }) => (
              <>
                <span
                  className={cn(
                    "absolute left-0 top-1/2 h-4 w-0.5 -translate-y-1/2 rounded-full bg-accent transition-opacity duration-200",
                    isActive ? "opacity-100" : "opacity-0",
                  )}
                  aria-hidden="true"
                />
                <Icon className="h-4 w-4" />
                <span className="flex-1">{label}</span>
                {label === "Favoritos" && likedCount > 0 && (
                  <span className="rounded-full bg-signal/15 px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-signal">
                    {likedCount}
                  </span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto space-y-2">
        <ShareQr />
        <ThemeToggle />
      </div>
    </aside>
  );
}

export { NAV_ITEMS };
