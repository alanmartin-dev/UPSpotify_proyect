export type HighlightSegment = {
  text: string;
  match: boolean;
};

export type MatchSource = "Título + Letra" | "Título" | "Artista" | "Letra" | "Semántica" | null;

/** Stopwords comunes (es + en) que el canal de letra TF-IDF ignora (solo se conservan en el título). */
const STOPWORDS = new Set([
  "de", "del", "la", "las", "el", "los", "un", "una", "unos", "unas", "en", "con", "por", "para",
  "que", "se", "su", "sus", "al", "lo", "es", "son", "mi", "mis", "tu", "tus", "te", "ti", "me",
  "nos", "le", "les", "si", "no", "ni", "ya", "mas", "pero", "como", "sin", "sobre", "entre",
  "the", "of", "to", "and", "in", "on", "for", "is", "are", "was", "were", "at", "by", "an",
  "it", "its", "my", "me", "we", "us", "you", "your", "he", "she", "they", "them", "or", "as",
  "be", "so", "if", "do", "up", "out", "from", "with", "that", "this", "but", "not", "all",
]);

function stripAccents(value: string): string {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function queryTokens(query: string, includeStopwords: boolean): string[] {
  const all = stripAccents(query)
    .split(/[^a-z0-9]+/)
    .filter((token) => token.length >= 2);
  if (includeStopwords) return all;
  const content = all.filter((token) => !STOPWORDS.has(token));
  // Fallback igual que en el backend: si toda la consulta son stopwords ("only you"), se conservan
  return content.length > 0 ? content : all;
}

function tokenMatches(cleanWord: string, tokens: string[]): boolean {
  return (
    cleanWord.length >= 2 &&
    tokens.some((token) => cleanWord === token || (token.length >= 3 && cleanWord.includes(token)))
  );
}

/**
 * Divide un texto en segmentos resaltando coincidencias con la consulta.
 * - `includeStopwords = false` (por defecto, para letra/snippet): ignora "de", "la", "the"...
 * - `includeStopwords = true` (para título): conserva stopwords igual que el índice `tfidf_title`.
 */
export function highlightLine(
  line: string,
  query: string,
  options?: { includeStopwords?: boolean },
): HighlightSegment[] {
  const tokens = queryTokens(query, options?.includeStopwords ?? false);
  if (tokens.length === 0) {
    return [{ text: line, match: false }];
  }

  return line.split(/(\s+)/).map((part) => {
    const clean = stripAccents(part).replace(/[^a-z0-9]/g, "");
    return { text: part, match: tokenMatches(clean, tokens) };
  });
}

function hasAnyMatch(text: string | undefined, tokens: string[]): boolean {
  if (!text || tokens.length === 0) return false;
  return stripAccents(text)
    .split(/[^a-z0-9]+/)
    .some((word) => tokenMatches(word, tokens));
}

/** Identifica visualmente si la canción coincidió por título, artista, letra o significado semántico. */
export function detectMatchSource(
  title: string,
  artist: string,
  snippet: string | undefined,
  query: string,
  isSemanticModel: boolean,
): MatchSource {
  const titleMatched = hasAnyMatch(title, queryTokens(query, true));
  const artistMatched = hasAnyMatch(artist, queryTokens(query, false));
  const lyricsMatched = hasAnyMatch(snippet, queryTokens(query, false));

  if (titleMatched && lyricsMatched) return "Título + Letra";
  if (titleMatched) return "Título";
  if (lyricsMatched) return "Letra";
  if (artistMatched) return "Artista";
  return isSemanticModel ? "Semántica" : null;
}
