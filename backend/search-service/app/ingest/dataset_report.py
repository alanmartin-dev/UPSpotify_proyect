"""Gráficos descriptivos del dataset (bitácora F1 y sección Experimentos del informe)."""

import csv
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

GENRE_LABEL = {"rock": "Rock", "electronic": "Electrónica", "hiphop": "Hip hop"}
LANG_COLOR = {"en": "#4C72B0", "es": "#DD8452"}


def _save(fig, path: Path) -> Path:
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def write_report(csv_path: Path, out_dir: Path) -> list[Path]:
    rows = list(csv.DictReader(Path(csv_path).open(encoding="utf-8")))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    genres = sorted({r["genre"] for r in rows})
    files = []

    langs = [l for l, _ in Counter(r["language"] for r in rows).most_common()]
    fig, ax = plt.subplots(figsize=(7, 4))
    bottom = [0] * len(genres)
    for lang in langs:
        counts = [sum(1 for r in rows if r["genre"] == g and r["language"] == lang) for g in genres]
        ax.bar([GENRE_LABEL.get(g, g) for g in genres], counts, bottom=bottom, label=lang,
               color=LANG_COLOR.get(lang, "#999999"))
        bottom = [b + c for b, c in zip(bottom, counts)]
    for i, total in enumerate(bottom):
        ax.text(i, total, str(total), ha="center", va="bottom")
    ax.set(title=f"Canciones por género e idioma (n={len(rows)})", ylabel="canciones")
    ax.legend(title="idioma")
    files.append(_save(fig, out_dir / "dataset-genero-idioma.png"))

    by_artist = Counter((r["seed_artist"], r["genre"]) for r in rows)
    items = sorted(by_artist.items(), key=lambda kv: (kv[0][1], kv[1]))
    fig, ax = plt.subplots(figsize=(7, max(3, 0.18 * len(items))))
    colors = {g: c for g, c in zip(genres, ("#55A868", "#C44E52", "#8172B2", "#937860"))}
    ax.barh([a for (a, _), _ in items], [n for _, n in items], color=[colors[g] for (_, g), _ in items])
    ax.set(title="Canciones por artista semilla", xlabel="canciones")
    ax.tick_params(axis="y", labelsize=7)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=colors[g]) for g in genres],
              labels=[GENRE_LABEL.get(g, g) for g in genres], loc="lower right")
    files.append(_save(fig, out_dir / "dataset-artistas.png"))

    fig, ax = plt.subplots(figsize=(7, 4))
    for g in genres:
        ax.hist([len(r["lyrics"].split()) for r in rows if r["genre"] == g], bins=30, alpha=0.55,
                label=GENRE_LABEL.get(g, g), color=colors[g])
    ax.set(title="Longitud de las letras", xlabel="palabras por canción", ylabel="canciones")
    ax.legend()
    files.append(_save(fig, out_dir / "dataset-longitud-letras.png"))

    years = [int(r["year"]) for r in rows if r["year"]]
    fig, ax = plt.subplots(figsize=(7, 4))
    if years:
        ax.hist(years, bins=range(min(years), max(years) + 2), color="#4C72B0")
    ax.set(title="Año de lanzamiento", xlabel="año", ylabel="canciones")
    files.append(_save(fig, out_dir / "dataset-anios.png"))

    return files
