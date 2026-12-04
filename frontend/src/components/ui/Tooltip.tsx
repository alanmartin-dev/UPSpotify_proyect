import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

type TooltipProps = {
  label: string;
  side?: "top" | "bottom";
  className?: string;
  children: ReactNode;
};

/**
 * Tooltip solo CSS. Reemplaza el `title` nativo en controles con icono.
 * Aparece con hover y con foco de teclado (focus-within).
 */
export function Tooltip({ label, side = "top", className, children }: TooltipProps) {
  return (
    <span className={cn("group/tooltip relative inline-flex", className)}>
      {children}
      <span
        role="tooltip"
        className={cn(
          "pointer-events-none absolute left-1/2 z-30 w-max max-w-[16rem] -translate-x-1/2 rounded-md border border-line bg-elevated px-2 py-1 text-[11px] font-medium leading-snug text-fg opacity-0 shadow-lg shadow-black/40 transition-opacity duration-150",
          "group-hover/tooltip:opacity-100 group-focus-within/tooltip:opacity-100",
          side === "top" ? "bottom-full mb-2" : "top-full mt-2",
        )}
      >
        {label}
      </span>
    </span>
  );
}
