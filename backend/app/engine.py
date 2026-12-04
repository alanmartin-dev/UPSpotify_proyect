"""Motor de búsqueda: TF-IDF (coseno), embeddings e híbrido con intención, y recomendaciones canción-a-canción."""
import csv
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from . import config
from .embeddings import APIEmbedder, SBertEmbedder, make_embedder
from .intent import Intent, allowed_genres, detect_intent, expand_query, genre_prior, mood_prior
from .nlp import clean_text, dedupe_lines, doc_terms, normalize_title, query_terms

MODES = ("tfidf", "embeddings", "hybrid")


def _identity(x):  # los documentos ya llegan tokenizados; función de módulo para poder serializar
    return x


def _mm(x):
    """Min-max a [0,1] para poder mezclar puntajes de escalas distintas."""
    x = np.asarray(x, dtype=np.float64)
    lo, hi = float(x.min()), float(x.max())
    return (x - lo) / (hi - lo) if hi > lo else np.zeros_like(x)


def load_songs(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        songs = list(csv.DictReader(f))
    for i, s in enumerate(songs):
        s["id"] = i
        s.setdefault("mood", "")
        s.setdefault("genre", "")
        s.setdefault("lang", "es")
    return songs


class Engine:
    def __init__(self, songs, v_meta, v_body, M, B, E, embedder, source=None, fingerprint=None):
        self.songs, self.v_meta, self.v_body = songs, v_meta, v_body
        self.M, self.B, self.E, self.embedder = M, B, E, embedder
        self.source = str(source) if source else None
        self.fingerprint = fingerprint or {}
        self.titles = [normalize_title(s.get("title", "")) for s in songs]
        self.keys = [self._song_key(i) for i in range(len(songs))]

    # ---------- construcción / persistencia ----------
    def _song_key(self, i):
        s = self.songs[i]
        return (str(s.get("artist", "")).strip().lower(), normalize_title(s.get("title", "")))

    @staticmethod
    def _embedding_model(kind: str) -> str:
        return config.EMBED_MODEL if kind in ("api", "ollama") else config.SBERT_MODEL

    @classmethod
    def build(cls, songs, source=None):
        meta = [doc_terms(f"{s.get('title', '')} {s.get('artist', '')}", s.get("lang", "es")) for s in songs]
        body = [doc_terms(dedupe_lines(s.get("lyrics", "")), s.get("lang", "es")) for s in songs]
        # TfidfVectorizer falla con vocabulario vacío; el dataset de ejemplo siempre tiene texto.
        if not any(meta):
            meta = [["__empty__"] for _ in songs]
        if not any(body):
            body = [["__empty__"] for _ in songs]
        max_df = 0.9 if len(songs) >= 2 else 1.0
        v_meta = TfidfVectorizer(analyzer=_identity, sublinear_tf=config.SUBLINEAR, max_df=max_df)
        v_body = TfidfVectorizer(analyzer=_identity, sublinear_tf=config.SUBLINEAR, max_df=max_df)
        M, B = v_meta.fit_transform(meta).tocsr(), v_body.fit_transform(body).tocsr()

        model = cls._embedding_model(config.EMBEDDER)
        emb = make_embedder(config.EMBEDDER, model, config.EMBED_URL, config.EMBED_KEY)
        texts = [
            f"Genero: {s.get('genre', '')}. Estado: {s.get('mood', '')}. "
            f"Artista: {s.get('artist', '')}. Cancion: {s.get('title', '')}. "
            f"{dedupe_lines(s.get('lyrics', ''))[:1800]}"
            for s in songs
        ]
        return cls(
            songs, v_meta, v_body, M, B, emb.fit_transform(texts), emb,
            source=source,
            fingerprint=cls._fingerprint(source, emb),
        )

    @staticmethod
    def _fingerprint(source, embedder):
        try:
            st = Path(source).stat()
            stat = {"source_mtime_ns": st.st_mtime_ns, "source_size": st.st_size}
        except Exception:
            stat = {"source_mtime_ns": None, "source_size": None}
        return {
            **stat,
            "alpha": config.ALPHA,
            "prefix": config.LANG_PREFIX,
            "sublinear": config.SUBLINEAR,
            "ngram": config.NGRAM,
            "line_lang": config.LINE_LANG,
            "embedder": getattr(embedder, "kind", "lsa"),
            "model": getattr(embedder, "model_name", None),
        }

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        e = self.embedder
        joblib.dump(
            dict(songs=self.songs, v_meta=self.v_meta, v_body=self.v_body, M=self.M, B=self.B, E=self.E,
                 kind=e.kind, model_name=getattr(e, "model_name", None), source=self.source,
                 fingerprint=self.fingerprint,
                 embed_url=getattr(e, "base_url", None),
                 lsa=e if e.kind == "lsa" else None),
            path,
        )

    @classmethod
    def load(cls, path):
        st = joblib.load(path)
        kind = st.get("kind", "lsa")
        if kind == "lsa":
            emb = st["lsa"]
        elif kind == "sbert":
            emb = SBertEmbedder(st["model_name"])
        elif kind == "api":
            emb = APIEmbedder(st["model_name"], st.get("embed_url") or config.EMBED_URL, config.EMBED_KEY)
        elif kind == "ollama":
            from .embeddings import OllamaEmbedder
            emb = OllamaEmbedder(st["model_name"], st.get("embed_url") or config.EMBED_URL)
        else:
            emb = make_embedder(config.EMBEDDER, config.SBERT_MODEL, config.EMBED_URL, config.EMBED_KEY)
        return cls(st["songs"], st["v_meta"], st["v_body"], st["M"], st["B"], st["E"], emb,
                   source=st.get("source"), fingerprint=st.get("fingerprint") or {})

    @classmethod
    def load_or_build(cls, songs_csv=None, index_path=None, force=False):
        songs_csv = Path(songs_csv or config.SONGS_CSV)
        index_path = Path(index_path or config.INDEX_PATH)

        # Si no existe el dataset real, cae al dataset sintético para que el proyecto arranque igual.
        if not songs_csv.exists():
            sample_songs = config.ROOT / "data" / "sample" / "songs.csv"
            sample_index = config.ROOT / "data" / "sample" / "index.joblib"
            if sample_songs.exists():
                print(f"[aviso] No existe {songs_csv}; usando dataset de ejemplo {sample_songs}")
                songs_csv, index_path = sample_songs, sample_index

        if index_path.exists() and not force:
            try:
                eng = cls.load(index_path)
                if songs_csv.exists() and eng.fingerprint:
                    expected = cls._fingerprint(songs_csv, eng.embedder)
                    stale = eng.fingerprint != expected
                    if config.EMBEDDER not in ("auto",) and eng.embedder.kind != config.EMBEDDER:
                        stale = True  # el usuario cambió UPS_EMBEDDER
                    if stale:
                        print(f"[aviso] Índice desactualizado ({index_path}); reconstruyendo...")
                        eng = cls.build(load_songs(songs_csv), source=songs_csv)
                        eng.save(index_path)
                return eng
            except Exception as e:
                print(f"[aviso] No se pudo cargar el índice ({type(e).__name__}: {e}); reconstruyendo...")

        if not songs_csv.exists():
            raise FileNotFoundError(
                f"No existe el dataset {songs_csv}. Ejecuta `python -m app.ingest` o `python make_sample.py`."
            )
        eng = cls.build(load_songs(songs_csv), source=songs_csv)
        eng.save(index_path)
        return eng

    def info(self):
        return {
            "songs": len(self.songs),
            "artists": len({s.get("artist", "") for s in self.songs}),
            "genres": sorted({s.get("genre", "") for s in self.songs if s.get("genre")}),
            "embedder": getattr(self.embedder, "kind", "lsa"),
            "model": getattr(self.embedder, "model_name", None),
            "source": self.source,
        }

    # ---------- puntajes ----------
    def _tfidf(self, qt):
        qm, qb = self.v_meta.transform([qt]), self.v_body.transform([qt])
        return (config.ALPHA * (self.M @ qm.T).toarray().ravel()
                + (1 - config.ALPHA) * (self.B @ qb.T).toarray().ravel())

    def _emb(self, query):
        return self.E @ self.embedder.encode([query])[0]

    def _exact_title_ids(self, query):
        q = normalize_title(query)
        if not q:
            return set()
        qt = set(q.split())
        found = set()
        for i, title in enumerate(self.titles):
            tt = set(title.split())
            if q == title or (len(qt) >= 2 and qt <= tt):
                found.add(i)
        return found

    # ---------- búsqueda ----------
    def search(self, query, mode="hybrid", k=10, n_recs=3):
        t0 = time.perf_counter()
        qt = query_terms(query)
        intent = detect_intent(query) if config.INTENT else Intent(name="")
        out = {"query": query, "mode": mode, "intent": intent.as_dict(), "notice": None, "results": []}
        if mode == "tfidf" and not qt:
            out["notice"] = "La consulta no contiene términos útiles (solo palabras vacías)."
            out["took_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            return out

        st = self._tfidf(qt) if mode in ("tfidf", "hybrid") else None
        emb_query = query if mode == "embeddings" else expand_query(query, intent)
        se = self._emb(emb_query) if mode in ("embeddings", "hybrid") else None
        if mode == "tfidf":
            score = st
        elif mode == "embeddings":
            score = se
        else:
            score = config.LAMBDA * _mm(st) + (1 - config.LAMBDA) * _mm(se)

        exact = self._exact_title_ids(query)
        prior = np.array([
            max(genre_prior(s.get("genre", ""), intent), 0.5 * mood_prior(s.get("mood", ""), intent))
            for s in self.songs
        ]) if intent.active else np.zeros(len(self.songs))

        if mode == "hybrid" and intent.active:
            score = score + config.GENRE_BOOST * prior
        if exact and mode != "tfidf":  # el modo tfidf se mantiene puro para la evaluación
            score[list(exact)] += config.EXACT_TITLE_BOOST
        if mode != "tfidf":
            mx = float(score.max()) if len(score) else 0.0
            if mx > 1.0:  # el boost puede pasar de 1; se reescala para que el score sea interpretable
                score = score / mx

        # En híbrido, si la intención es clara, limitamos a sus géneros. El título exacto
        # siempre se conserva (p. ej. "De Música Ligera" aunque sea rock).
        allowed = allowed_genres(intent)
        use_filter = mode == "hybrid" and bool(allowed)
        mask = np.ones(len(self.songs), dtype=bool)
        if use_filter:
            mask = np.array([s.get("genre", "") in allowed or i in exact
                             for i, s in enumerate(self.songs)])
            if mask.sum() < max(1, min(k, 3)):
                use_filter = False
                mask = np.ones(len(self.songs), dtype=bool)
                out["notice"] = "No hay suficientes canciones del género pedido; se amplió la búsqueda."

        order = np.argsort(-score, kind="stable")
        picked, picked_keys = [], set()
        for j in order:
            if not mask[j]:
                continue
            if mode == "tfidf":
                if st[j] <= 0:
                    continue
            elif score[j] < config.MIN_SCORE:
                continue
            key = self.keys[j]
            if key in picked_keys:  # evita duplicados por remaster/feat en el top
                continue
            picked.append(int(j))
            picked_keys.add(key)
            if len(picked) >= k:
                break

        if not picked and not out["notice"]:
            out["notice"] = "No hay resultados suficientemente similares. Prueba con otras palabras o género."
        elif mode != "tfidf" and len(picked) < k and not out["notice"]:
            out["notice"] = f"Solo {len(picked)} canciones superan el umbral de similitud."

        top_set = set(picked)
        for rank, j in enumerate(picked, 1):
            item = self._item(j, score[j])
            item["rank"] = rank
            item["snippet"] = self._snippet(self.songs[j], qt)
            item["recommendations"] = self._recommend(j, top_set, mode, n_recs, intent, picked_keys)
            out["results"].append(item)
        out["took_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        return out

    def _item(self, j, score):
        s = self.songs[j]
        item = {"id": j, "title": s.get("title", ""), "artist": s.get("artist", ""),
                "genre": s.get("genre", ""), "lang": s.get("lang", ""),
                "score": round(float(score), 4)}
        if s.get("mood"):
            item["mood"] = s["mood"]
        return item

    @staticmethod
    def _snippet(song, qt):
        raw = [l.strip() for l in clean_text(song.get("lyrics", "")).splitlines() if l.strip()]
        if not raw:
            return ""
        lang = song.get("lang", "es")
        # Descarta líneas sin contenido real ([offset], "Mmm, ba, de", "uh, yeah"...).
        lines = [l for l in raw if doc_terms(l, lang, ngrams=False)]
        if not lines:
            lines = raw
        qs = {t for t in qt if "|" not in t}
        best, best_hits = 0, 0
        for n, line in enumerate(lines):
            hits = len(qs & set(doc_terms(line, lang, ngrams=False)))
            if hits > best_hits:
                best, best_hits = n, hits
        if best_hits == 0:
            return "\n".join(lines[:3])
        start = min(best, max(0, len(lines) - 3))
        return "\n".join(lines[start:start + 3])

    # ---------- recomendaciones (similitud entre canciones) ----------
    def _recommend(self, i, exclude, mode, n, intent, exclude_keys=None):
        meta = (self.M @ self.M[i].T).toarray().ravel()
        body = (self.B @ self.B[i].T).toarray().ravel()
        if mode == "tfidf":
            sim = config.REC_META_WEIGHT * meta + config.REC_BODY_WEIGHT * body
        elif mode == "embeddings":
            sim = (self.E @ self.E[i]).ravel()
        else:
            emb = (self.E @ self.E[i]).ravel()
            sim = (config.REC_META_WEIGHT * meta + config.REC_BODY_WEIGHT * body
                   + config.REC_EMB_WEIGHT * emb)
        sim = np.asarray(sim, dtype=np.float64).copy()

        genre_i = self.songs[i].get("genre", "")
        allowed = allowed_genres(intent) if intent.active else set()
        parent_allowed = (genre_i in allowed) if allowed else True
        for j in range(len(self.songs)):
            same_genre = self.songs[j].get("genre") == genre_i
            if same_genre:
                sim[j] += config.REC_GENRE_BOOST
            elif intent.active and parent_allowed and self.songs[j].get("genre") in allowed:
                sim[j] += config.REC_GENRE_BOOST * 0.5 * max(
                    genre_prior(self.songs[j].get("genre", ""), intent),
                    0.5 * mood_prior(self.songs[j].get("mood", ""), intent),
                )

        blocked = set(exclude) | {i}
        sim[list(blocked)] = -np.inf

        picks, per_artist = [], {}
        seen_keys = set(exclude_keys or set())

        def add(j, fallback=False):
            artist = self.songs[j].get("artist", "")
            if per_artist.get(artist, 0) >= config.MAX_PER_ARTIST:
                return False
            key = self.keys[j]
            if key in seen_keys:
                return False
            per_artist[artist] = per_artist.get(artist, 0) + 1
            seen_keys.add(key)
            item = self._item(int(j), max(0.0, sim[j]))
            item["snippet"] = self._snippet(self.songs[j], [])
            if fallback:
                item["fallback"] = True
            picks.append(item)
            return True

        def pick_pass(predicate, threshold, fallback=False):
            for j in np.argsort(-sim, kind="stable"):
                if len(picks) >= n:
                    break
                if np.isneginf(sim[j]) or not predicate(int(j)):
                    continue
                if not fallback:
                    if mode == "tfidf" and sim[j] <= 0:
                        continue
                    if sim[j] < threshold:
                        continue
                add(int(j), fallback=fallback)

        # 1) Primero el mismo género que la canción: las recomendaciones deben parecerse a ELLA.
        if mode == "embeddings":
            pick_pass(lambda j: True, config.MIN_REC_SCORE)
        else:
            pick_pass(lambda j: self.songs[j].get("genre") == genre_i, config.MIN_REC_SCORE)

        # 2) Si faltan, géneros de la intención de la consulta (marcadas como relleno).
        if len(picks) < n and mode != "embeddings":
            allowed_pred = (lambda j: self.songs[j].get("genre") in allowed) if allowed else \
                           (lambda j: self.songs[j].get("genre") == genre_i)
            pick_pass(allowed_pred, config.MIN_REC_SCORE, fallback=True)

        # 3) Último recurso: cualquier canción no usada (dataset muy pequeño).
        if len(picks) < n:
            pick_pass(lambda j: True, 0.0, fallback=True)

        return picks
