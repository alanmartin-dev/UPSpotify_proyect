"""F4 — Motor unificado: Búsqueda (Top 10) + Recomendación Independiente con K-Means (Top 3)."""

from dataclasses import dataclass
from pathlib import Path
import time

import numpy as np
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.infra.orm import Song
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.kmeans import LyricsClusterModel
from app.retrieval.snippet import extract_snippet
from app.retrieval.tfidf import TfidfIndex


@dataclass
class SongMeta:
    id: int
    title: str
    artist: str
    album: str | None
    genre: str
    language: str
    cover_url: str | None
    preview_url: str | None
    external_url: str | None
    lyrics: str


class SearchEngine:
    def __init__(
        self,
        search_index: TfidfIndex,
        rec_index: TfidfIndex,
        cluster_model: LyricsClusterModel,
        catalog: dict[int, SongMeta],
        preprocessor: TextPreprocessor | None = None,
    ):
        self.search_index = search_index
        self.rec_index = rec_index
        self.cluster_model = cluster_model
        self.catalog = catalog
        self.pp = preprocessor or TextPreprocessor()

        # Mapas rápidos de fila en matriz
        self._row_by_id = {sid: idx for idx, sid in enumerate(rec_index.song_ids)}
        self._genres = np.array([catalog[sid].genre for sid in search_index.song_ids])

    @classmethod
    def load_from_dir(cls, models_dir: Path, db_engine: Engine) -> "SearchEngine":
        models_dir = Path(models_dir)
        search_idx = TfidfIndex.load(models_dir / "search_tfidf")
        rec_idx = TfidfIndex.load(models_dir / "rec_tfidf")
        clusters = LyricsClusterModel.load(models_dir / "kmeans")

        with Session(db_engine) as session:
            songs = session.scalars(select(Song)).all()
            catalog = {
                s.id: SongMeta(
                    id=s.id, title=s.title, artist=s.artist, album=s.album,
                    genre=s.genre, language=s.language or "en",
                    cover_url=s.cover_url, preview_url=s.preview_url,
                    external_url=s.external_url, lyrics=s.lyrics,
                )
                for s in songs
            }
        return cls(search_idx, rec_idx, clusters, catalog)

    def search(self, query: str, genre: str | None = None, top_k: int = 10) -> dict:
        t0 = time.perf_counter()
        query_terms = self.pp.query_with_bigrams(query)
        if not query_terms:
            return {"query": query, "terms": [], "latency_ms": 0.0, "results": []}

        scores = self.search_index.scores(query_terms)

        # Filtro opcional por uno de los 3 géneros (electronic, hiphop, rock)
        if genre and genre.lower() != "all":
            scores = np.where(self._genres == genre.lower(), scores, 0.0)

        # CORRECCIÓN BUG [0.0000]: solo filas con similitud estrictamente > 0
        valid_rows = np.flatnonzero(scores > 0.0)
        if valid_rows.size == 0:
            elapsed = round((time.perf_counter() - t0) * 1000, 2)
            return {"query": query, "terms": query_terms, "latency_ms": elapsed, "results": []}

        ordered_valid = valid_rows[np.argsort(-scores[valid_rows])[:top_k]]
        top10_song_ids = {self.search_index.song_ids[r] for r in ordered_valid}

        results = []
        for row_idx in ordered_valid:
            song_id = self.search_index.song_ids[row_idx]
            meta = self.catalog[song_id]
            snippet = extract_snippet(meta.lyrics, query_terms, self.pp, meta.language)
            recs = self._recommend_top3(song_id, excluded_ids=top10_song_ids)

            results.append({
                "id": meta.id,
                "title": meta.title,
                "artist": meta.artist,
                "album": meta.album,
                "genre": meta.genre,
                "language": meta.language,
                "score": round(float(scores[row_idx]), 4),
                "cluster_id": int(self.cluster_model.labels[self._row_by_id[song_id]]),
                "snippet": snippet,
                "cover_url": meta.cover_url,
                "preview_url": meta.preview_url,
                "external_url": meta.external_url,
                "recommendations": recs,
            })

        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        return {"query": query, "terms": query_terms, "latency_ms": elapsed, "results": results}

    def _recommend_top3(self, source_song_id: int, excluded_ids: set[int], n_recs: int = 3, genre_bonus: float = 0.12) -> list[dict]:
        """Calcula las 3 recomendaciones usando matriz SIN artista + Clúster K-Means."""
        src_row = self._row_by_id[source_song_id]
        src_meta = self.catalog[source_song_id]
        src_cluster = self.cluster_model.labels[src_row]

        # Similitud coseno pura sobre contenido lírico (matriz L2-normalizada)
        lyric_sims = (self.rec_index.matrix @ self.rec_index.matrix[src_row].T).toarray().ravel()

        # Candidatas primarias: mismo clúster K-Means y fuera del Top 10
        candidate_rows = [
            r for r, sid in enumerate(self.rec_index.song_ids)
            if sid not in excluded_ids
            and sid != source_song_id
            and self.cluster_model.labels[r] == src_cluster
            and lyric_sims[r] > 0.0
        ]

        # Respaldo: si el clúster quedó con menos de 3 opciones válidas, amplía al mismo género
        if len(candidate_rows) < n_recs:
            extra = [
                r for r, sid in enumerate(self.rec_index.song_ids)
                if sid not in excluded_ids
                and sid != source_song_id
                and r not in candidate_rows
                and self.catalog[sid].genre == src_meta.genre
                and lyric_sims[r] > 0.0
            ]
            candidate_rows.extend(extra)

        # Ranking híbrido: similitud lírica + afinidad suave de género/idioma
        scored = []
        for r in candidate_rows:
            cand_meta = self.catalog[self.rec_index.song_ids[r]]
            bonus = genre_bonus if cand_meta.genre == src_meta.genre else 0.0
            lang_bonus = 0.05 if cand_meta.language == src_meta.language else 0.0
            final_score = float(lyric_sims[r]) + bonus + lang_bonus
            scored.append((final_score, float(lyric_sims[r]), cand_meta))

        scored.sort(key=lambda x: x[0], reverse=True)

        # Regla de variedad: máximo 1 canción repetida del mismo artista origen en las 3 recomendadas
        chosen = []
        artist_counts: dict[str, int] = {}
        for _, raw_cos, cand_meta in scored:
            limit = 1 if cand_meta.artist == src_meta.artist else 1
            if artist_counts.get(cand_meta.artist, 0) >= limit:
                continue
            artist_counts[cand_meta.artist] = artist_counts.get(cand_meta.artist, 0) + 1
            chosen.append({
                "id": cand_meta.id,
                "title": cand_meta.title,
                "artist": cand_meta.artist,
                "genre": cand_meta.genre,
                "language": cand_meta.language,
                "score": round(raw_cos, 4),
                "cover_url": cand_meta.cover_url,
                "preview_url": cand_meta.preview_url,
            })
            if len(chosen) == n_recs:
                break

        return chosen