"""Consultas sintéticas de búsqueda de un elemento conocido (la respuesta correcta es la canción de origen)."""

import random

from app.nlp.preprocess import TextPreprocessor


def verse_lines(lyrics: str, min_words: int = 6) -> list[str]:
    """Líneas distintas con al menos `min_words` palabras (el estribillo repetido cuenta una vez)."""
    seen = dict.fromkeys(line.strip() for line in lyrics.splitlines() if len(line.split()) >= min_words)
    return list(seen)


def short_verse(line: str, n_words: int, seed: str) -> str:
    """`n_words` palabras consecutivas de un verso (lo que un usuario recuerda a medias)."""
    words = line.split()
    start = random.Random(seed).randrange(len(words) - n_words + 1)
    return " ".join(words[start:start + n_words])


def bag_queries(bag: str, preprocessor: TextPreprocessor, n_words: int, seed: str) -> str:
    """Para letras sin orden (MSD): `n_words` palabras de contenido distintas, con probabilidad ∝ frecuencia."""
    words = [w for w in bag.split() if preprocessor.tokenize(w)]
    rng, picked = random.Random(seed), []
    while words and len(picked) < n_words:
        word = rng.choice(words)
        picked.append(word)
        words = [w for w in words if w != word]
    return " ".join(picked)
