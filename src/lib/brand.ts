/**
 * Colores de marca como constantes JS.
 *
 * El canvas del splash no puede leer CSS custom properties, así que comparte
 * aquí los mismos stops que `index.css`. Si cambia la paleta, cambia en ambos.
 */
export const BRAND = {
  ink: "#060A14",
  highlight: "#A9C7FF",
  accent: "#4F8CFF",
  soft: "#8B7CFF",
  fg: "#F2F6FC",
} as const;

/** Stops del wordmark, de claro a violeta. */
export const BRAND_GRADIENT = [BRAND.highlight, BRAND.accent, BRAND.soft] as const;
