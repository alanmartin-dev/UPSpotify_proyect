"""Lectores de los benchmarks → SongRecord (el mismo modelo que usa la búsqueda del proyecto).

- JamendoLyrics (Hugging Face `jamendolyrics/jamendolyrics`, metadata.jsonl): letra completa por líneas.
- MSD musiXmatch (mxm_dataset_test.txt.zip): letra como bolsa de palabras (top 5000, ya con stemming);
  títulos y artistas de mxm_779k_matches.txt.zip.
- Last.fm (lastfm_test.zip): canciones similares por comportamiento de usuarios → verdad de la recomendación.
- UPSpotify (data/canciones.csv): el corpus propio, como distractor.
"""

import csv
import json
import zipfile
from pathlib import Path

from app.domain.models import SongRecord


def _record(i: int, title: str, artist: str, genre: str, lyrics: str, language: str,
            external_url: str | None = None, year: int | None = None) -> SongRecord:
    return SongRecord(id=i, title=title, artist=artist, album=None, genre=genre, year=year, duration_ms=None,
                      cover_url=None, preview_url=None, external_url=external_url, lyrics=lyrics, language=language)


def load_jamendo(path: Path, languages=("es", "en"), id_offset: int = 1_000_000) -> list[SongRecord]:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r["language"] in languages]
    return [_record(id_offset + i, r["title"], r["artist"], r["genre"], r["text"], r["language"], r["url"])
            for i, r in enumerate(rows)]


def _lines(zip_path: Path):
    with zipfile.ZipFile(zip_path) as z, z.open(z.namelist()[0]) as f:
        for raw in f:
            line = raw.decode("utf-8", "replace").rstrip("\n")
            if line and not line.startswith("#"):
                yield line


def load_msd(mxm_zip: Path, matches_zip: Path, id_offset: int = 2_000_000) -> tuple[list[SongRecord], dict[int, str]]:
    """Canciones del split de test de musiXmatch con título conocido. Devuelve (canciones, id → track_id MSD)."""
    vocabulary: list[str] = []
    bags: list[tuple[str, list[tuple[int, int]]]] = []
    for line in _lines(mxm_zip):
        if line.startswith("%"):
            vocabulary = line[1:].split(",")
            continue
        tid, _mxm, *pairs = line.split(",")
        bags.append((tid, [(int(w), int(c)) for w, c in (p.split(":") for p in pairs)]))

    wanted = {tid for tid, _ in bags}
    names: dict[str, tuple[str, str]] = {}
    for line in _lines(matches_zip):
        tid, _a, _t, _mxm, artist, title = line.split("<SEP>")
        if tid in wanted:
            names[tid] = (title, artist)

    songs, tids = [], {}
    for tid, pairs in bags:
        if tid not in names:
            continue
        title, artist = names[tid]
        words = " ".join(" ".join([vocabulary[w - 1]] * c) for w, c in pairs)  # índices desde 1
        song_id = id_offset + len(songs)
        songs.append(_record(song_id, title, artist, "msd", words, "en", f"msd:{tid}"))
        tids[song_id] = tid
    return songs, tids


def load_lastfm_similars(zip_path: Path, keep: set[str], min_score: float = 0.0) -> dict[str, list[tuple[str, float]]]:
    """Similares de Last.fm de las canciones en `keep`, limitadas a destinos también en `keep`."""
    result = {}
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if not name.endswith(".json"):
                continue
            tid = name.rsplit("/", 1)[-1][:-5]
            if tid not in keep:
                continue
            sims = [(t, float(s)) for t, s in json.loads(z.read(name))["similars"]
                    if t in keep and t != tid and float(s) >= min_score]
            if sims:
                result[tid] = sims
    return result


def load_upspotify_csv(path: Path) -> list[SongRecord]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [_record(i, r["title"], r["artist"], r["genre"], r["lyrics"], r["language"], r.get("external_url") or None,
                    int(r["year"]) if r.get("year") else None)
            for i, r in enumerate(rows, 1)]
