import type { ButtonHTMLAttributes, HTMLAttributes } from "react";
import { cn } from "@/lib/cn";

/** Chip estático: géneros, metadatos, etiquetas. */
export function Chip({ className, ...props }: HTMLAttributes<HTMLSpanElement>) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border border-line/70 bg-ink/45 px-2.5 py-0.5 text-[11px] text-muted backdrop-blur-sm",
        className,
      )}
      {...props}
    />
  );
}

/** Chip interactivo: sugerencias, búsquedas recientes. */
export function ChipButton({
  className,
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type={type}
      className={cn(
        "cursor-pointer rounded-full border border-line/70 bg-ink/45 px-3 py-1.5 text-xs text-muted transition hover:border-accent/45 hover:bg-accent/[0.06] hover:text-fg",
        className,
      )}
      {...props}
    />
  );
}
