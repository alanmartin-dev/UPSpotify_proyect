"""Reglas de limpieza del dataset (funciones puras)."""

import random
import re
import unicodedata

from app.domain.models import TrackMeta

# primaryGenreName de iTunes → familia del proyecto. Se compara en minúsculas y sin tildes.
_FAMILIES = {
    "rock": ("rock", "alternative", "alternativo", "metal", "punk", "grunge", "indie"),
    "electronic": ("electronic", "electronica", "dance", "house", "techno", "trance", "dubstep",
                   "drum & bass", "edm", "electro"),
    "hiphop": ("hip-hop", "hip hop", "rap", "urbano latino", "trap"),
}

_VARIANT = re.compile(
    r"\b(live|en vivo|en directo|gira|unplugged|remix|remixed|mix|dub|vip|extended|demo|acoustic|acustico|"
    r"instrumental|karaoke|a ?capella|edit|rehearsal|sped up|slowed|version)\b",
    re.IGNORECASE,
)
# "Album/Single/Original Version" o "Remastered" son la canción original: no son variantes.
_ORIGINAL_VERSION = re.compile(r"\b(album|single|original|remaster(ed)?)\s+version\b|^\W*remaster", re.IGNORECASE)
_BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def genre_family(itunes_genre: str | None) -> str | None:
    if not itunes_genre:
        return None
    g = _plain(itunes_genre)
    for family, keys in _FAMILIES.items():
        if any(k in g for k in keys):
            return family
    return None


def is_variant(title: str) -> bool:
    """Versiones no originales: en vivo, remix, demo, acústica, etc.

    Se revisa lo que va entre paréntesis/corchetes y lo que sigue a " - ".
    """
    parts = _BRACKETS.findall(title)
    if " - " in title:
        parts.append(title.split(" - ", 1)[1])
    extras = " ".join(_ORIGINAL_VERSION.sub(" ", _plain(p)) for p in parts)
    return bool(_VARIANT.search(extras))


def normalize_title(title: str) -> str:
    base = _BRACKETS.sub(" ", title).split(" - ", 1)[0]
    return re.sub(r"\s+", " ", _plain(base)).strip()


def matches_artist(artist_name: str, seed_artist: str) -> bool:
    return _plain(seed_artist) in _plain(artist_name)


def dedupe(tracks: list[TrackMeta]) -> list[TrackMeta]:
    """Una canción por título normalizado: la de lanzamiento más antiguo (la original).

    Se llama con las canciones de UN artista semilla, así que no se compara `artist`:
    iTunes escribe la misma colaboración de formas distintas ("A" vs "A, B & C").
    """
    best: dict[str, TrackMeta] = {}
    for t in tracks:
        key = normalize_title(t.title)
        current = best.get(key)
        if current is None or (t.year or 9999, t.external_id) < (current.year or 9999, current.external_id):
            best[key] = t
    return sorted(best.values(), key=lambda t: t.external_id)


def usable_lyrics(text: str | None, instrumental: bool, min_words: int) -> bool:
    return bool(text) and not instrumental and len(text.split()) >= min_words


def balanced_sample(pools: dict[str, list], per_genre: int, seed: int) -> dict[str, list]:
    """Hasta `per_genre` elementos por género, muestreados con semilla fija."""
    rng = random.Random(seed)
    out = {}
    for genre in sorted(pools):
        items = list(pools[genre])
        out[genre] = items if len(items) <= per_genre else rng.sample(items, per_genre)
    return out
