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
 * Portadas generadas: diez prensados fríos que comparten la paleta de la app
 * (hielo, periwinkle, acero y navys derivados de #0B1320/#334155). La variedad
 * viene del motivo y del ángulo, no de saturar el color.
 */
const RECIPES: readonly CoverRecipe[] = [
  { light: "#C7D2FE", mid: "#4A5B82", base: "#0B1320", angle: 135, motif: "rings" },
  { light: "#9FB4CB", mid: "#35506B", base: "#08111C", angle: 120, motif: "halo" },
  { light: "#E2E8F0", mid: "#4B6178", base: "#0B1320", angle: 145, motif: "bands" },
  { light: "#B7C8E3", mid: "#3B4F68", base: "#071019", angle: 158, motif: "grid" },
  { light: "#D3CAE8", mid: "#4C4568", base: "#0A0F1B", angle: 108, motif: "halo" },
  { light: "#8FA1BF", mid: "#2F4159", base: "#070E18", angle: 100, motif: "bands" },
  { light: "#C9C3DD", mid: "#4E4B6B", base: "#0A111C", angle: 128, motif: "rings" },
  { light: "#A9B8CC", mid: "#334155", base: "#071019", angle: 150, motif: "grid" },
  { light: "#DCE4EE", mid: "#486078", base: "#0B1320", angle: 124, motif: "bands" },
  { light: "#B5BEDD", mid: "#3E4A6B", base: "#08101B", angle: 140, motif: "halo" },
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
