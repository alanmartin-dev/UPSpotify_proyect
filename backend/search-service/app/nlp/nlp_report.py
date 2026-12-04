"""Estadísticas del preprocesamiento sobre el corpus (bitácora F2 y sección Experimentos)."""

import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from app.nlp.preprocess import TextPreprocessor, document_text  # noqa: E402

STAGES = ("tokens", "sin_stopwords", "stemming")
# "documento" = lo que se guarda en songs.clean_text: título completo + artista y letra filtrados
ALL_STAGES = STAGES + ("documento",)
GENRE_LABEL = {"rock": "Rock", "electronic": "Electrónica", "hiphop": "Hip hop"}


def corpus_stats(songs: list[dict], pp: TextPreprocessor, top_n: int = 15) -> dict:
    counters = {stage: Counter() for stage in ALL_STAGES}
    by_genre: dict[str, Counter] = {}
    empty = 0
    for song in songs:
        steps = pp.steps(document_text(song["title"], song["artist"], song["lyrics"]), song["language"])
        for stage in STAGES:
            counters[stage].update(steps[stage])
        doc = pp.song_document(song["title"], song["artist"], song["lyrics"], song["language"])
        counters["documento"].update(doc)
        empty += not doc
        by_genre.setdefault(song["genre"], Counter()).update(doc)
    n = len(songs)
    return {
        "documents": n,
        "empty_documents": empty,
        "stages": {
            stage: {"total": sum(c.values()), "vocab": len(c), "mean_per_doc": round(sum(c.values()) / n, 1) if n else 0}
            for stage, c in counters.items()
        },
        "top_terms_by_genre": {g: c.most_common(top_n) for g, c in sorted(by_genre.items())},
    }


def write_report(songs: list[dict], pp: TextPreprocessor, out_dir: Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stats = corpus_stats(songs, pp)
    files = [out_dir / "nlp-stats.json"]
    files[0].write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")

    labels = ["tokens", "sin stopwords", "stemming", "documento\n(título completo)"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, key, title in ((axes[0], "total", "Tokens totales"), (axes[1], "vocab", "Vocabulario (términos únicos)")):
        values = [stats["stages"][s][key] for s in ALL_STAGES]
        ax.bar(labels, values, color=["#8C8C8C", "#4C72B0", "#55A868", "#C44E52"])
        ax.tick_params(axis="x", labelsize=8)
        for i, v in enumerate(values):
            ax.text(i, v, f"{v:,}".replace(",", "."), ha="center", va="bottom", fontsize=9)
        ax.set_title(title)
    fig.suptitle(f"Preprocesamiento del corpus (n={stats['documents']} canciones)")
    fig.tight_layout()
    files.append(out_dir / "nlp-vocabulario-por-etapa.png")
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)

    genres = list(stats["top_terms_by_genre"])
    fig, axes = plt.subplots(1, len(genres), figsize=(4 * len(genres), 5))
    for ax, genre in zip(list(axes) if len(genres) > 1 else [axes], genres):
        terms = stats["top_terms_by_genre"][genre][::-1]
        ax.barh([t for t, _ in terms], [c for _, c in terms], color="#4C72B0")
        ax.set_title(GENRE_LABEL.get(genre, genre))
        ax.tick_params(axis="y", labelsize=8)
    fig.suptitle("Términos más frecuentes tras el preprocesamiento (stems)")
    fig.tight_layout()
    files.append(out_dir / "nlp-top-terminos-por-genero.png")
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)
    return files
