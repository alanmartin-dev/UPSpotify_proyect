import { NavLink } from "react-router-dom";
import { Brand } from "@/components/layout/Brand";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { ShareQr } from "@/components/ui/ShareQr";
import { NAV_ITEMS } from "@/components/layout/Sidebar";
import { cn } from "@/lib/cn";

export function MobileHeader() {
  return (
    <header className="flex items-center justify-between gap-3 border-b border-line/60 px-4 py-3 lg:hidden">
      <Brand />
      <nav className="flex items-center gap-1" aria-label="Navegación principal">
        <ShareQr compact />
        <ThemeToggle compact />
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            aria-label={label}
            className={({ isActive }) =>
              cn(
                "grid h-9 w-9 place-items-center rounded-full transition",
                isActive ? "bg-accent/15 text-accent" : "text-muted hover:bg-elevated hover:text-fg",
              )
            }
          >
            <Icon className="h-4 w-4" />
          </NavLink>
        ))}
      </nav>
    </header>
  );
}
