"""F1: construye data/canciones.csv a partir de una fuente musical y una de letras."""

import csv
import hashlib
import json
import random
import statistics
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import yaml
from langdetect.detector_factory import PROFILES_DIRECTORY, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException

from app.domain.models import Lyrics, TrackMeta
from app.domain.ports import LyricsSource, MusicSource
from app.ingest.cleaning import balanced_sample, dedupe, genre_family, is_variant, normalize_title, usable_lyrics

CSV_COLUMNS = [
    "source", "external_id", "title", "artist", "album", "genre", "source_genre", "year", "duration_ms",
    "cover_url", "preview_url", "external_url", "lyrics", "lyrics_source", "language", "seed_artist",
]


@dataclass(frozen=True)
class DatasetConfig:
    seed: int
    per_genre: int
    max_per_artist: int
    min_words: int
    artists: dict[str, list[str]]
    out_csv: Path
    out_stats: Path

    @classmethod
    def from_yaml(cls, path: Path, base_dir: Path) -> "DatasetConfig":
        raw = yaml.safe_load(Path(path).read_text())
        return cls(
            seed=raw["seed"], per_genre=raw["per_genre"], max_per_artist=raw["max_per_artist"],
            min_words=raw["min_words"], artists=raw["artists"],
            out_csv=base_dir / raw["out_csv"], out_stats=base_dir / raw["out_stats"],
        )


LANGUAGES = ("en", "es")
_factory: DetectorFactory | None = None


def detect_language(text: str) -> str:
    """'en' o 'es'. El detector solo conoce esos dos perfiles: las letras repetitivas
    ("Steam machine" ×10) ya no se clasifican como checo o galés."""
    global _factory
    if _factory is None:
        _factory = DetectorFactory()
        _factory.load_json_profile([(Path(PROFILES_DIRECTORY) / lang).read_text() for lang in LANGUAGES])
        _factory.set_seed(0)  # langdetect es aleatorio: semilla fija = resultado reproducible
    detector = _factory.create()
    detector.append(text)
    try:
        return detector.detect()
    except LangDetectException:
        return LANGUAGES[0]


def _row(track: TrackMeta, genre: str, lyrics: Lyrics, seed_artist: str) -> dict:
    return {
        "source": "itunes", "external_id": track.external_id, "title": track.title, "artist": track.artist,
        "album": track.album, "genre": genre, "source_genre": track.source_genre, "year": track.year,
        "duration_ms": track.duration_ms, "cover_url": track.cover_url, "preview_url": track.preview_url,
        "external_url": track.external_url, "lyrics": lyrics.text.strip(), "lyrics_source": "lrclib",
        "language": detect_language(lyrics.text), "seed_artist": seed_artist,
    }


def song_key(title: str, lyrics: str) -> str:
    """Identidad de una canción independiente de la edición (trackId) y del artista semilla."""
    text = normalize_title(title) + "\x1f" + " ".join(lyrics.split()).casefold()
    return hashlib.sha256(text.encode()).hexdigest()


def _songs_for_artist(artist: str, genre: str, cfg: DatasetConfig, music: MusicSource,
                      lyrics_source: LyricsSource, dropped: Counter, seen: set[str]) -> list[dict]:
    """`seen` guarda trackIds y claves de canción ya aceptadas (de cualquier artista semilla)."""
    candidates = []
    for t in music.tracks_by_artist(artist):
        if t.external_id in seen:
            continue
        if is_variant(t.title):
            dropped["variant"] += 1
        elif genre_family(t.source_genre) != genre:
            dropped["genre_mismatch"] += 1
        elif not t.preview_url:
            dropped["no_preview"] += 1
        else:
            candidates.append(t)

    unique = dedupe(candidates)
    dropped["duplicate"] += len(candidates) - len(unique)
    random.Random(f"{cfg.seed}:{artist}").shuffle(unique)

    rows = []
    for i, t in enumerate(unique):
        if len(rows) == cfg.max_per_artist:
            dropped["artist_cap"] += len(unique) - i
            break
        lyr = lyrics_source.lyrics_for(t)
        if lyr is None or not lyr.text:
            dropped["no_lyrics"] += 1
        elif lyr.instrumental:
            dropped["instrumental"] += 1
        elif not usable_lyrics(lyr.text, lyr.instrumental, cfg.min_words):
            dropped["short_lyrics"] += 1
        elif song_key(t.title, lyr.text) in seen:
            dropped["duplicate_other_seed"] += 1  # colaboración entre dos artistas semilla
        else:
            seen.update((t.external_id, song_key(t.title, lyr.text)))
            rows.append(_row(t, genre, lyr, artist))
    return rows


def _stats(rows: list[dict], dropped: Counter) -> dict:
    words = [len(r["lyrics"].split()) for r in rows]
    return {
        "songs_total": len(rows),
        "artists_total": len({r["seed_artist"] for r in rows}),
        "by_genre": dict(sorted(Counter(r["genre"] for r in rows).items())),
        "by_language": dict(Counter(r["language"] for r in rows).most_common()),
        "by_seed_artist": dict(Counter(r["seed_artist"] for r in rows).most_common()),
        "lyrics_words": {
            "mean": round(statistics.mean(words), 1) if words else 0,
            "median": statistics.median(words) if words else 0,
            "min": min(words, default=0), "max": max(words, default=0),
        },
        "dropped": {k: v for k, v in sorted(dropped.items()) if v},
    }


def build_dataset(cfg: DatasetConfig, music: MusicSource, lyrics: LyricsSource,
                  log: Callable[[str], None] = lambda _: None) -> dict:
    dropped: Counter = Counter()
    seen: set[str] = set()
    pools: dict[str, list[dict]] = {}
    for genre in sorted(cfg.artists):
        pools[genre] = []
        for artist in cfg.artists[genre]:
            rows = _songs_for_artist(artist, genre, cfg, music, lyrics, dropped, seen)
            pools[genre].extend(rows)
            log(f"[{genre:10s}] {artist:30s} +{len(rows):3d}  (total {genre}: {len(pools[genre])})")

    sample = balanced_sample(pools, cfg.per_genre, cfg.seed)
    rows = sorted((r for g in sample.values() for r in g), key=lambda r: (r["genre"], r["artist"], r["title"], r["external_id"]))

    cfg.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with cfg.out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    stats = _stats(rows, dropped)
    stats["pool_before_balance"] = {g: len(v) for g, v in sorted(pools.items())}
    stats["seed"] = cfg.seed
    cfg.out_stats.parent.mkdir(parents=True, exist_ok=True)
    cfg.out_stats.write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
    return stats
