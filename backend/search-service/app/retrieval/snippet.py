"""F4 — Extracción del fragmento más relevante de la letra original."""

import re
from app.nlp.preprocess import TextPreprocessor, normalize

_BRACKET_LINE = re.compile(r"^\s*\[.*\]\s*$")


def extract_snippet(
    lyrics: str,
    query_stems: list[str],
    preprocessor: TextPreprocessor,
    language: str | None = "en",
    window_lines: int = 3,
) -> str:
    """Devuelve las `window_lines` líneas consecutivas con más coincidencias de la consulta."""
    lines = [
        ln.strip() for ln in lyrics.splitlines()
        if ln.strip() and not _BRACKET_LINE.match(ln)
    ]
    if not lines:
        return ""
    if len(lines) <= window_lines:
        return "\n".join(lines)

    # Solo unigramas para localizar líneas (los bigramas llevan '_')
    target_stems = {t for t in query_stems if "_" not in t}
    if not target_stems:
        return "\n".join(lines[:window_lines])

    stem_fn = preprocessor._stemmers.get(language or "en", preprocessor._stemmers["en"])
    line_hits = []
    for line in lines:
        tokens = normalize(line).split()
        stems_in_line = {stem_fn(t) for t in tokens} | set(tokens)
        line_hits.append(len(target_stems & stems_in_line))

    # Ventana deslizante de 3 versos
    best_start, best_score = 0, -1
    for i in range(len(lines) - window_lines + 1):
        score = sum(line_hits[i : i + window_lines])
        if score > best_score:
            best_score = score
            best_start = i

    # Si el match ocurrió solo por el nombre del artista o título, devuelve el inicio limpio
    if best_score <= 0:
        return "\n".join(lines[:window_lines])
    return "\n".join(lines[best_start : best_start + window_lines])