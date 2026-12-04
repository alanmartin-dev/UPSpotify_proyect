function hashSeed(seed: string): number {
  let hash = 2166136261;
  for (let i = 0; i < seed.length; i += 1) {
    hash ^= seed.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

/** Gradiente estable (en la gama azul) derivado del id de la canción. */
export function coverGradient(seed: string): string {
  const hash = hashSeed(seed);
  const hueA = 190 + (hash % 60); // 190 - 250 (cian -> azul)
  const hueB = 225 + ((hash >> 4) % 55); // 225 - 280 (azul -> violeta)
  const deg = 115 + (hash % 90);
  return `linear-gradient(${deg}deg, hsl(${hueA} 92% 60%) 0%, hsl(${hueB} 78% 44%) 55%, hsl(${hueB} 62% 20%) 100%)`;
}

/** Color de glow para la portada activa. */
export function coverGlow(seed: string): string {
  const hash = hashSeed(seed);
  const hue = 190 + (hash % 60);
  return `hsla(${hue}, 92%, 62%, 0.38)`;
}
