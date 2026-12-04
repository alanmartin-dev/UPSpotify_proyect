export type HighlightSegment = {
  text: string;
  match: boolean;
};

function stripAccents(value: string): string {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

/**
 * Divide una línea de letra en segmentos resaltando las palabras que coinciden
 * con los términos de la consulta (insensible a tildes y mayúsculas).
 */
export function highlightLine(line: string, query: string): HighlightSegment[] {
  const tokens = stripAccents(query)
    .split(/[^a-z0-9]+/)
    .filter((token) => token.length >= 2);

  if (tokens.length === 0) {
    return [{ text: line, match: false }];
  }

  const parts = line.split(/(\s+)/);
  return parts.map((part) => {
    const clean = stripAccents(part).replace(/[^a-z0-9]/g, "");
    const match =
      clean.length >= 2 &&
      tokens.some((token) => clean === token || (token.length >= 3 && clean.includes(token)));
    return { text: part, match };
  });
}
