import { useId, type SVGProps } from "react";
import { cn } from "@/lib/cn";

/**
 * Mark de UPSpotify: la "U coseno".
 *
 * Un solo trazo dibuja una U y, a la vez, la curva de similitud; el nodo del
 * extremo derecho es el punto de match. Ver DESIGN.md §6.1.
 *
 * El SVG escala con `className`; los ids de gradiente son únicos por instancia
 * para que sidebar y header móvil no se pisen.
 */
export function LogoMark({ className, ...props }: SVGProps<SVGSVGElement>) {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const fillId = `ups-mark-fill-${uid}`;
  const edgeId = `ups-mark-edge-${uid}`;

  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      aria-hidden="true"
      className={cn("h-9 w-9 shrink-0", className)}
      {...props}
    >
      <defs>
        <linearGradient
          id={fillId}
          x1="6"
          y1="2"
          x2="34"
          y2="40"
          gradientUnits="userSpaceOnUse"
        >
          <stop style={{ stopColor: "var(--color-highlight)" }} />
          <stop offset="0.52" style={{ stopColor: "var(--color-accent)" }} />
          <stop offset="1" style={{ stopColor: "var(--color-accent-soft)" }} />
        </linearGradient>
        <linearGradient
          id={edgeId}
          x1="8"
          y1="2"
          x2="32"
          y2="26"
          gradientUnits="userSpaceOnUse"
        >
          <stop style={{ stopColor: "#FFFFFF", stopOpacity: 0.38 }} />
          <stop offset="1" style={{ stopColor: "#FFFFFF", stopOpacity: 0 }} />
        </linearGradient>
      </defs>

      <rect width="40" height="40" rx="12" fill={`url(#${fillId})`} />
      <rect
        x="0.75"
        y="0.75"
        width="38.5"
        height="38.5"
        rx="11.25"
        stroke={`url(#${edgeId})`}
        strokeWidth="1.5"
      />

      <path
        d="M14 11.2V19.2C14 23.8 16.7 26.4 20 26.4C23.3 26.4 26 23.8 26 19.2V13.4"
        style={{ stroke: "var(--color-ink)" }}
        strokeWidth="3.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="26" cy="10.8" r="2.4" style={{ fill: "var(--color-ink)" }} />
    </svg>
  );
}
