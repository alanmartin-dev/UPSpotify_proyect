import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

export type ButtonVariant = "primary" | "secondary" | "outline" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg" | "icon";

const VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "bg-gradient-to-br from-highlight via-accent to-accent-strong text-on-accent shadow-lg shadow-accent/15 hover:brightness-105",
  secondary: "bg-elevated text-fg hover:bg-line/80",
  outline: "border border-line text-fg hover:border-accent/55 hover:bg-elevated",
  ghost: "text-muted hover:bg-elevated hover:text-fg",
  danger: "border border-line text-muted hover:border-red-400/40 hover:text-red-300",
};

const SIZES: Record<ButtonSize, string> = {
  sm: "h-8 gap-1.5 rounded-lg px-3 text-xs",
  md: "h-9 gap-2 rounded-xl px-3.5 text-sm",
  lg: "h-10 gap-2 rounded-xl px-4 text-sm",
  icon: "h-8 w-8 rounded-full",
};

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
};

/**
 * Botón base del sistema. Ver DESIGN.md §6.
 * El foco visible lo aporta la regla global `:focus-visible` de index.css.
 */
export function Button({
  variant = "primary",
  size = "md",
  type = "button",
  className,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex cursor-pointer items-center justify-center font-semibold tracking-[-0.01em] transition active:scale-95",
        "disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none disabled:active:scale-100",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  );
}
