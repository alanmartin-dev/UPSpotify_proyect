"""Auditoría de canciones.csv: invariantes que el dataset final debe cumplir."""

import csv
import random
from pathlib import Path

import httpx

from app.ingest.build_dataset import song_key
from app.ingest.cleaning import genre_family, is_variant, matches_artist, normalize_title


def audit_rows(rows: list[dict], min_words: int = 50) -> dict[str, bool]:
    return {
        "ids únicos": len({r["external_id"] for r in rows}) == len(rows),
        "sin variantes (live/remix/...)": not any(is_variant(r["title"]) for r in rows),
        "artista coincide con el semilla": all(matches_artist(r["artist"], r["seed_artist"]) for r in rows),
        "género iTunes = familia asignada": all(genre_family(r["source_genre"]) == r["genre"] for r in rows),
        "sin duplicados (artista semilla, título)":
            len({(r["seed_artist"].casefold(), normalize_title(r["title"])) for r in rows}) == len(rows),
        "sin la misma canción en dos artistas semilla (título + letra)":
            len({song_key(r["title"], r["lyrics"]) for r in rows}) == len(rows),
        f"letra >= {min_words} palabras": all(len(r["lyrics"].split()) >= min_words for r in rows),
        "idioma solo en/es": {r["language"] for r in rows} <= {"en", "es"},
        "todas con previewUrl": all(r["preview_url"] for r in rows),
        "todas con carátula": all(r["cover_url"] for r in rows),
        "todas con duración (durationMs es obligatorio en types.ts)": all(r["duration_ms"] for r in rows),
    }


def check_previews(rows: list[dict], n: int, seed: int) -> list[tuple[int, dict]]:
    """HEAD a una muestra reproducible de previewUrl (red real)."""
    sample = random.Random(seed).sample(rows, min(n, len(rows)))
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        return [(client.head(r["preview_url"]).status_code, r) for r in sample]


def run_audit(csv_path: Path, previews: int, seed: int) -> bool:
    rows = list(csv.DictReader(Path(csv_path).open(encoding="utf-8")))
    print(f"Auditoría de {csv_path} ({len(rows)} filas)\n")
    results = audit_rows(rows)
    for name, ok in results.items():
        print(f"  [{'OK' if ok else 'FALLA'}] {name}")
    all_ok = all(results.values())
    missing_year = sum(not r["year"] for r in rows)
    print(f"  [info] sin año: {missing_year} (year es opcional en types.ts)")
    if previews:
        checked = check_previews(rows, previews, seed)
        print(f"\npreviewUrl reproducibles (muestra de {len(checked)}, seed={seed}):")
        for status, r in checked:
            print(f"  {status} {r['artist'][:24]:24s} - {r['title'][:36]}")
        ok = sum(status == 200 for status, _ in checked)
        print(f"  {ok}/{len(checked)} responden 200")
        all_ok = all_ok and ok == len(checked)
    print(f"\nRESULTADO: {'OK' if all_ok else 'FALLA'}")
    return all_ok
