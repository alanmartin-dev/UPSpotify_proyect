import { NavLink } from "react-router-dom";
import { Heart, Home, Search, Sparkles } from "lucide-react";
import { Brand } from "@/components/layout/Brand";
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
    <aside className="hidden w-60 shrink-0 flex-col border-r border-line/70 bg-surface/40 px-3 py-5 lg:flex xl:w-64">
      <Brand />

      <nav className="mt-8 space-y-1" aria-label="Navegación principal">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition",
                isActive
                  ? "bg-accent/10 text-accent"
                  : "text-muted hover:bg-elevated hover:text-fg",
              )
            }
          >
            <Icon className="h-4 w-4" />
            <span className="flex-1">{label}</span>
            {label === "Favoritos" && likedCount > 0 && (
              <span className="rounded-full bg-signal/15 px-1.5 py-0.5 text-[10px] font-semibold text-signal">
                {likedCount}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto rounded-2xl border border-line/70 bg-ink/50 p-3.5">
        <div className="flex items-center gap-2 text-highlight">
          <Sparkles className="h-4 w-4" />
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em]">Motor</p>
        </div>
        <p className="mt-2 text-xs leading-relaxed text-muted">
          Similitud coseno sobre embeddings. Devuelve <span className="text-fg">10 canciones</span> y{" "}
          <span className="text-fg">3 similares</span> por cada una.
        </p>
        <p className="mt-3 border-t border-line/60 pt-2.5 text-[10px] uppercase tracking-[0.16em] text-muted/70">
          Prototipo · datos mock
        </p>
      </div>
    </aside>
  );
}

export { NAV_ITEMS };
