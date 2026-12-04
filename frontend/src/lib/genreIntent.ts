const GENRE_ALIASES: Record<string, string[]> = {
  rock: ["rock", "rockero", "rockera"],
  hiphop: ["hiphop", "hip hop", "rap", "trap"],
  electronic: ["electronic", "electronica", "edm", "techno", "tecno", "house"],
};

function normalizeQuery(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

/**
 * Detecta si la consulta pide explícitamente un género del catálogo
 * (ej. "rock en español" -> "rock", "hip hop" -> "hiphop").
 */
export function detectGenreFromQuery(query: string): string | null {
  const padded = ` ${normalizeQuery(query)} `;
  const matches = Object.entries(GENRE_ALIASES)
    .filter(([, aliases]) => aliases.some((alias) => padded.includes(` ${alias} `)))
    .map(([genre]) => genre);

  return matches.length === 1 ? matches[0] : null;
}
