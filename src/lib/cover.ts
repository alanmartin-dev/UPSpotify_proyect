function hashSeed(seed: string): number {
  let hash = 2166136261;
  for (let i = 0; i < seed.length; i += 1) {
    hash ^= seed.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

export type CoverMotif = "rings" | "bands" | "grid" | "halo";

export type CoverRecipe = {
  /** Tono más claro, arriba a la izquierda. */
  light: string;
  /** Tono medio: el cuerpo de la portada. */
  mid: string;
  /** Base casi negra, abajo. */
  base: string;
  angle: number;
  motif: CoverMotif;
};

/**
 * Diez "prensados" curados. Nada de HSL infinito: cada portada comparte
 * profundidad y solo cambia de familia (cobalto, azure, índigo, violeta,
 * acero, grafito, azul-teal, ciruela, royal, hielo).
 */
const RECIPES: readonly CoverRecipe[] = [
  { light: "#3D74E8", mid: "#1A3A80", base: "#060B17", angle: 135, motif: "rings" },
  { light: "#2E8BD6", mid: "#14527F", base: "#05101A", angle: 120, motif: "halo" },
  { light: "#5A5BE0", mid: "#2A2A7A", base: "#07081A", angle: 145, motif: "bands" },
  { light: "#7B5BD6", mid: "#3D2178", base: "#0B0718", angle: 158, motif: "halo" },
  { light: "#5B7196", mid: "#2A3A52", base: "#060A12", angle: 108, motif: "grid" },
  { light: "#66718A", mid: "#2C3444", base: "#070A10", angle: 100, motif: "bands" },
  { light: "#2C88A8", mid: "#104C60", base: "#041016", angle: 128, motif: "rings" },
  { light: "#8A5BC0", mid: "#452170", base: "#0C0714", angle: 150, motif: "grid" },
  { light: "#4169D8", mid: "#1C2F72", base: "#050A18", angle: 124, motif: "bands" },
  { light: "#6E9AC8", mid: "#2B4C70", base: "#071019", angle: 140, motif: "halo" },
];

/** Receta estable derivada del id de la canción. */
export function coverRecipe(seed: string): CoverRecipe {
  return RECIPES[hashSeed(seed) % RECIPES.length];
}

/** Degradado base de la portada. Las capas de textura las añade `Cover`. */
export function coverGradient(seed: string): string {
  const { light, mid, base, angle } = coverRecipe(seed);
  return `linear-gradient(${angle}deg, ${light} 0%, ${mid} 46%, ${base} 100%)`;
}

/** Halo de la portada activa (panel derecho y reproductor). */
export function coverGlow(seed: string): string {
  const { light } = coverRecipe(seed);
  return `radial-gradient(circle at 50% 45%, ${light}59 0%, transparent 68%)`;
}
