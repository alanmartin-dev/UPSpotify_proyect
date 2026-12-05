import { useId, type SVGProps } from "react";
import { cn } from "@/lib/cn";

/**
 * Mark de UPSpotify, adaptado del logo de `referencias/logo_upstf.jpeg`.
 *
 * Octágono de trazo fino, la U sólida con su leve extrusión, el nodo de match
 * arriba a la derecha y los dos píxeles de la esquina inferior izquierda. El
 * trazo usa la paleta nueva (hielo → periwinkle → acero) y las sombras se
 * resuelven con `track`, no con negro puro.
 *
 * Los ids de gradiente son únicos por instancia para que el sidebar y el header
 * móvil puedan convivir en la misma página.
 */
export function LogoMark({ className, ...props }: SVGProps<SVGSVGElement>) {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const edgeId = `ups-mark-edge-${uid}`;
  const uId = `ups-mark-u-${uid}`;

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
          id={edgeId}
          x1="4"
          y1="3"
          x2="36"
          y2="37"
          gradientUnits="userSpaceOnUse"
        >
          <stop style={{ stopColor: "var(--color-highlight)" }} />
          <stop offset="0.56" style={{ stopColor: "var(--color-accent)" }} />
          <stop offset="1" style={{ stopColor: "var(--color-accent-strong)" }} />
        </linearGradient>
        <linearGradient
          id={uId}
          x1="13"
          y1="10"
          x2="27"
          y2="29"
          gradientUnits="userSpaceOnUse"
        >
          <stop style={{ stopColor: "var(--color-highlight)" }} />
          <stop offset="0.52" style={{ stopColor: "var(--color-accent)" }} />
          <stop offset="1" style={{ stopColor: "var(--color-accent-strong)" }} />
        </linearGradient>
      </defs>

      {/* Octágono del contenedor. */}
      <path
        d="M12.4 2.6H27.6L37.4 12.4V27.6L27.6 37.4H12.4L2.6 27.6V12.4L12.4 2.6Z"
        stroke={`url(#${edgeId})`}
        strokeWidth="1.6"
        strokeLinejoin="round"
      />

      {/* Extrusión de la U: profundidad sin suciedad. */}
      <path
        d="M13.4 10V19.4C13.4 24.9 16.3 28.6 20 28.6C23.7 28.6 26.6 24.9 26.6 19.4V11.1"
        stroke="var(--color-track)"
        strokeWidth="4.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        opacity="0.9"
        transform="translate(1.15 1.2)"
      />

      {/* La U: el trazo de similitud termina en el nodo. */}
      <path
        d="M13.4 10V19.4C13.4 24.9 16.3 28.6 20 28.6C23.7 28.6 26.6 24.9 26.6 19.4V11.1"
        stroke={`url(#${uId})`}
        strokeWidth="4.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* Nodo de match, pegado al extremo derecho de la U. */}
      <circle
        cx="26.4"
        cy="9.4"
        r="2.6"
        stroke="var(--color-accent)"
        strokeWidth="2.1"
      />

      {/* Los dos píxeles de la marca, al pie de la U. */}
      <rect x="8.6" y="24.2" width="3.1" height="3.1" fill="var(--color-accent)" />
      <rect
        x="11.6"
        y="28"
        width="2"
        height="2"
        fill="var(--color-accent-strong)"
        opacity="0.9"
      />
    </svg>
  );
}
