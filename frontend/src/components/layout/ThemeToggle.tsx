import { Moon, Sun } from "lucide-react";
import { useTheme } from "@/app/ThemeProvider";
import { cn } from "@/lib/cn";

export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const { theme, toggleTheme } = useTheme();
  const nextTheme = theme === "dark" ? "light" : "dark";
  const Icon = theme === "dark" ? Sun : Moon;

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={`Activar modo ${nextTheme === "light" ? "claro" : "oscuro"}`}
      title={`Activar modo ${nextTheme === "light" ? "claro" : "oscuro"}`}
      aria-pressed={theme === "light"}
      className={cn(
        "inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-line/70 text-sm font-medium text-muted transition hover:border-accent/50 hover:bg-elevated/70 hover:text-fg active:scale-95",
        compact ? "h-9 w-9 rounded-full lg:hidden" : "h-9 w-full px-3",
      )}
    >
      <Icon className="h-4 w-4" aria-hidden="true" />
      {!compact && <span>Modo {nextTheme === "light" ? "claro" : "oscuro"}</span>}
    </button>
  );
}
