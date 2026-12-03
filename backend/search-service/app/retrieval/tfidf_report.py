"""Gráficos del índice TF-IDF: distribución del idf y términos extremos (bitácora F3 e informe)."""

from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from app.retrieval.tfidf import TfidfIndex  # noqa: E402


def lowest_idf(index: TfidfIndex, n: int = 15) -> list[tuple[str, int, float]]:
    """(término, df, idf) de los n términos presentes en más canciones (idf más bajo)."""
    order = np.lexsort((np.array(index.terms), index.idf))[:n]
    return [(index.terms[i], int(index.df[i]), float(index.idf[i])) for i in order]


def distinctive_terms(index: TfidfIndex, n: int = 15, min_df: int = 3) -> list[tuple[str, int, float]]:
    """(término, df, peso máximo) de los términos con mayor peso TF-IDF en alguna canción.

    Muchos términos empatan en idf máximo (df = 1), así que el idf solo no distingue; el peso
    final (wtf · idf, normalizado) sí muestra qué términos definen una canción. min_df evita rarezas.
    """
    max_weight = index.matrix.max(axis=0).toarray().ravel()
    candidates = [i for i in range(len(index.terms)) if index.df[i] >= min_df]
    best = sorted(candidates, key=lambda i: (-max_weight[i], index.terms[i]))[:n]
    return [(index.terms[i], int(index.df[i]), round(float(max_weight[i]), 6)) for i in best]


def write_report(index: TfidfIndex, out_dir: Path, min_df: int = 3) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n_docs = index.meta.get("n_docs", len(index.song_ids))
    files = []

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(index.idf, bins=40, color="#4C72B0")
    singles = int((index.df == 1).sum())
    ax.set(title=f"Distribución del idf ({len(index.terms):,} términos, N={n_docs})".replace(",", "."),
           xlabel="idf = log10(N / df)", ylabel="términos")
    ax.annotate(f"{singles:,} términos en 1 sola canción\n(idf máximo = {np.log10(n_docs):.2f})".replace(",", "."),
                xy=(np.log10(n_docs), singles), xytext=(0.35, 0.75), textcoords="axes fraction",
                arrowprops={"arrowstyle": "->"}, fontsize=8)
    fig.tight_layout()
    files.append(out_dir / "tfidf-idf-distribucion.png")
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 5))
    panels = ((axes[0], lowest_idf(index), "idf más bajo (en muchas canciones)", "idf", "#C44E52"),
              (axes[1], distinctive_terms(index, min_df=min_df),
               f"Más distintivos: mayor peso TF-IDF (df ≥ {min_df})", "peso máximo en una canción", "#55A868"))
    for ax, rows, title, xlabel, color in panels:
        rows = rows[::-1]
        ax.barh([f"{t} (df={df})" for t, df, _ in rows], [v for _, _, v in rows], color=color)
        ax.set(title=title, xlabel=xlabel)
        ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    files.append(out_dir / "tfidf-idf-extremos.png")
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)
    return files
