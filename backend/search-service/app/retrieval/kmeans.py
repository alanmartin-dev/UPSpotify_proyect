"""F4 — Clustering K-Means sobre vectores TF-IDF de letra (sin artista)."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import sparse
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score


class LyricsClusterModel:
    def __init__(self, labels: np.ndarray, centroids: np.ndarray, song_ids: list[int], meta: dict):
        self.labels = labels
        self.centroids = centroids
        self.song_ids = song_ids
        self.meta = meta

    @classmethod
    def fit(
        cls,
        matrix: sparse.csr_matrix,
        song_ids: list[int],
        n_clusters: int = 9,
        seed: int = 42,
    ) -> "LyricsClusterModel":
        n_samples = matrix.shape[0]
        effective_k = min(n_clusters, max(1, n_samples - 1)) if n_samples > 1 else 1

        km = KMeans(n_clusters=effective_k, init="k-means++", n_init=10, random_state=seed)
        labels = km.fit_predict(matrix)

        if effective_k > 1 and n_samples > effective_k:
            sil = float(silhouette_score(matrix, labels, metric="cosine"))
        else:
            sil = 0.0

        meta = {
            "n_clusters": effective_k,
            "n_docs": int(n_samples),
            "inertia": float(km.inertia_),
            "silhouette_cosine": round(sil, 4),
            "seed": seed,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        return cls(labels.astype(int), km.cluster_centers_, list(song_ids), meta)

    def save(self, directory: Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(directory / "kmeans_centroids.npz", centroids=self.centroids)
        payload = {
            "meta": self.meta,
            "song_ids": self.song_ids,
            "labels": self.labels.tolist(),
        }
        (directory / "kmeans.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, directory: Path) -> "LyricsClusterModel":
        directory = Path(directory)
        payload = json.loads((directory / "kmeans.json").read_text(encoding="utf-8"))
        centroids = np.load(directory / "kmeans_centroids.npz")["centroids"]
        return cls(
            np.array(payload["labels"], dtype=int),
            centroids,
            payload["song_ids"],
            payload["meta"],
        )


def evaluate_k_range(
    matrix: sparse.csr_matrix,
    k_values: list[int] | None = None,
    seed: int = 42,
) -> list[dict]:
    """Calcula inercia y Silhouette por cada K para el informe académico."""
    if k_values is None:
        k_values = [3, 6, 9, 12, 15]
    n_samples = matrix.shape[0]
    results = []
    for k in k_values:
        if k <= 1 or k >= n_samples:
            continue
        km = KMeans(n_clusters=k, init="k-means++", n_init=10, random_state=seed)
        labels = km.fit_predict(matrix)
        sil = float(silhouette_score(matrix, labels, metric="cosine"))
        results.append({
            "k": k,
            "inertia": round(float(km.inertia_), 2),
            "silhouette_cosine": round(sil, 4),
        })
    return results