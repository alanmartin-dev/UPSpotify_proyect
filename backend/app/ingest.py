"""Construye el dataset con APIs reales (sin API key):
   - Deezer: artista → sus canciones más populares      https://api.deezer.com
   - LRCLIB: letra de cada canción                        https://lrclib.net/api
Uso:  python -m app.ingest --artists data/artists.json --out data/songs.csv --per-artist 4
Las respuestas se guardan en data/cache/, así que puedes cortar y reanudar sin repetir peticiones.
"""
import argparse
import csv
import hashlib
import json
import re
import time
from pathlib import Path

import requests

from . import config
from .nlp import detect_lang, normalize_title

HEADERS = {"User-Agent": "UPSpotify-student-project/0.2 (Universidad Politecnica Salesiana)"}
DEEZER, LRCLIB = "https://api.deezer.com", "https://lrclib.net/api"
CACHE = config.ROOT / "data" / "cache"

# Trozos de título que no aportan a la identidad de la canción.
_PAREN = re.compile(
    r"\s*[\(\[](?:[^)\]]*(?:feat\.?|ft\.?|remaster|live|version|edit|mono|stereo|bonus|"
    r"deluxe|radio|unplugged|from|soundtrack|mix|remix|official|audio|video|lyrics?|spotify)[^)\]]*)[\)\]]",
    re.I,
)
_DASH = re.compile(
    r"\s*[-–—]\s*(?:remaster(?:ed|izado)?|live|version|edit|mono|stereo|bonus|deluxe|radio|"
    r"unplugged|from|soundtrack|mix|remix|official|audio|video|lyrics?)\b.*$",
    re.I,
)
_FEAT = re.compile(r"\s+(?:feat\.?|ft\.?)\s+.*$", re.I)
_BARE = re.compile(
    r"\s+(?:remaster(?:ed|izado)?|live|version|edit|mono|stereo|bonus|deluxe|radio|unplugged)\b"
    r"(?:\s+\d{4})?\s*$",
    re.I,
)


def clean_title(title: str) -> str:
    """Elimina remaster/feat/live/from/... sin romper títulos legítimos."""
    original = (title or "").strip()
    t = original
    for _ in range(4):
        before = t
        t = _PAREN.sub("", t)
        t = _DASH.sub("", t)
        t = _FEAT.sub("", t)
        t = _BARE.sub("", t)
        t = re.sub(r"\s+", " ", t).strip(" -–—")
        if t == before:
            break
    return t or original


def get_json(url, params=None, pause=0.25):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.md5((url + json.dumps(params or {}, sort_keys=True)).encode()).hexdigest() + ".json")
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=20)
            if r.status_code == 429:
                time.sleep(2.0 * (attempt + 1))
                continue
            data = None if r.status_code == 404 else (r.raise_for_status() or r.json())
            f.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(pause)
            return data
        except requests.RequestException:
            time.sleep(1.5 * (attempt + 1))
    return None  # fallo de red: no se cachea, se reintenta en la próxima ejecución


def top_tracks(artist, limit):
    found = get_json(f"{DEEZER}/search/artist", {"q": artist, "limit": 1})
    if not found or not found.get("data"):
        return []
    top = get_json(f"{DEEZER}/artist/{found['data'][0]['id']}/top", {"limit": limit * 2})
    titles, seen = [], set()
    for t in (top or {}).get("data", []):
        title = clean_title(t.get("title", ""))
        key = normalize_title(title)
        if title and key not in seen:
            seen.add(key)
            titles.append(title)
        if len(titles) >= limit:
            break
    return titles


def lyrics_for(artist, title):
    data = get_json(f"{LRCLIB}/get", {"artist_name": artist, "track_name": title})
    if not data or not data.get("plainLyrics"):
        hits = get_json(f"{LRCLIB}/search", {"artist_name": artist, "track_name": title}) or []
        data = next((h for h in hits if h.get("plainLyrics")), None)
    text = (data or {}).get("plainLyrics") or ""
    return "" if "instrumental" in text.lower() and len(text) < 400 else text


def load_genres(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artists", type=Path, default=config.ROOT / "data" / "artists.json")
    ap.add_argument("--genres", type=Path, default=config.ROOT / "data" / "genres.json")
    ap.add_argument("--out", type=Path, default=config.SONGS_CSV)
    ap.add_argument("--per-artist", type=int, default=4)
    ap.add_argument("--only-genres", help="lista separada por comas: rock,pop,balada")
    ap.add_argument("--min-lyrics", type=int, default=200)
    a = ap.parse_args()

    artists = json.loads(a.artists.read_text(encoding="utf-8"))
    genres = load_genres(a.genres)
    only = {g.strip().lower() for g in (a.only_genres or "").split(",") if g.strip()}

    rows, seen = [], set()
    for genre, names in artists.items():
        if only and genre.lower() not in only:
            continue
        mood = ", ".join(genres.get(genre, {}).get("moods", []))
        for artist in names:
            kept = 0
            for title in top_tracks(artist, a.per_artist * 3):
                key = (artist.lower().strip(), normalize_title(title))
                if key in seen or kept >= a.per_artist:
                    continue
                seen.add(key)
                text = lyrics_for(artist, title)
                if len(text) < a.min_lyrics:
                    continue
                lang = detect_lang(text)
                if not lang:
                    continue
                rows.append(dict(title=title, artist=artist, genre=genre, mood=mood,
                                 lang=lang, lyrics=text.strip()))
                kept += 1
            print(f"[{genre}] {artist}: {kept} canciones con letra (total {len(rows)})")

    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["title", "artist", "genre", "mood", "lang", "lyrics"])
        w.writeheader()
        w.writerows(rows)
    print(f"Dataset: {len(rows)} canciones → {a.out}")


if __name__ == "__main__":
    main()
