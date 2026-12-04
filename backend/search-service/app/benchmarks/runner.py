"""Ejecución de los benchmarks con el pipeline del proyecto (F2–F5).

Búsqueda = recuperación de un elemento conocido: cada consulta sale de UNA canción y se mide en qué puesto
queda esa canción (Recall@1, Recall@10, MRR; score 0 = no encontrada, como en la búsqueda real).
Recomendación = las 3 de TfidfRecommender para una canción, contra una verdad externa
(Last.fm en MSD; género/idioma en Jamendo) y contra el azar.
"""

import random
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from app.benchmarks.datasets import load_jamendo, load_lastfm_similars, load_msd, load_upspotify_csv
from app.benchmarks.metrics import (random_precision_at_k, rank_of, same_artist_baseline, songs_by_artist,
                                    summarize_ranks, title_group)
from app.benchmarks.pipeline import build_search_service
from app.benchmarks.queries import bag_queries, short_verse, verse_lines
from app.nlp.preprocess import TextPreprocessor, normalize

ALL = "todas"


# ---------- piezas comunes ----------

def _scores(service, text: str) -> np.ndarray:
    return np.clip(np.asarray(service.retriever.scores(service.build_query(text)), dtype=float), 0.0, 1.0)


def run_cases(service, cases: list[dict]) -> list[dict]:
    """cases: {kind, group, text, target} → añade `rank` (None = score 0, la búsqueda no la devolvería)."""
    ids = np.asarray(service.retriever.song_ids)
    return [{**c, "rank": rank_of(_scores(service, c["text"]), ids, c["target"])} for c in cases]


def summarize_cases(ranked: list[dict]) -> dict:
    by = defaultdict(list)
    for c in ranked:
        by[(c["kind"], c["group"])].append(c["rank"])
        by[(c["kind"], ALL)].append(c["rank"])
    out = defaultdict(dict)
    for (kind, group), ranks in sorted(by.items()):
        out[kind][group] = summarize_ranks(ranks)
    return dict(out)


def _timed(fn, repetitions: int, warmup: int = 1) -> list[float]:
    for _ in range(warmup):
        fn()
    times = []
    for _ in range(repetitions):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000)
    return times


def _timing_row(operation: str, times: list[float], per: int = 1) -> dict:
    per_item = [t / per for t in times]
    return {"operacion": operation, "n": len(times), "media_ms": statistics.mean(per_item),
            "desv_ms": statistics.stdev(per_item) if len(per_item) > 1 else 0.0, "por": per}


def _timings(service, songs, pp, cases, rec_ids, repetitions, seed) -> list[dict]:
    rng = random.Random(seed)
    sample_cases = rng.sample(cases, min(200, len(cases)))
    sample_recs = rng.sample(rec_ids, min(200, len(rec_ids)))
    return [
        _timing_row(f"indexar {len(songs)} canciones (2 índices TF-IDF)",
                    _timed(lambda: build_search_service(songs, pp), repetitions, warmup=0)),
        _timing_row("consulta (preprocesar + coseno con todo el corpus)",
                    _timed(lambda: [_scores(service, c["text"]) for c in sample_cases], repetitions),
                    per=len(sample_cases)),
        _timing_row("búsqueda completa: top 10 + fragmentos + 3 recomendaciones × 10",
                    _timed(lambda: [service.search(c["text"]) for c in sample_cases[:50]], repetitions),
                    per=len(sample_cases[:50])),
        _timing_row("3 recomendaciones para 1 canción",
                    _timed(lambda: [service.recommender.recommend([i], k=3) for i in sample_recs], repetitions),
                    per=len(sample_recs)),
    ]


# ---------- JamendoLyrics ----------

def jamendo_cases(songs, cfg: dict) -> list[dict]:
    seed, cases = cfg["seed"], []
    for s in songs:
        cases.append({"kind": "título", "group": s.language, "text": s.title, "target": s.id})
        cases.append({"kind": "título + artista", "group": s.language, "text": f"{s.title} {s.artist}", "target": s.id})
        for i, line in enumerate(verse_lines(s.lyrics, cfg["min_verse_words"])):
            cases.append({"kind": "verso", "group": s.language, "text": line, "target": s.id})
            cases.append({"kind": f"verso corto ({cfg['short_verse_words']} palabras)", "group": s.language,
                          "text": short_verse(line, cfg["short_verse_words"], f"{seed}:{s.id}:{i}"), "target": s.id})
    return cases


def _agreement(service, songs, attr: str) -> dict:
    """% de recomendaciones con el mismo `attr` que la canción de origen, frente al azar."""
    by_id = {s.id: s for s in songs}
    counts = Counter(getattr(s, attr) for s in songs)
    same = total = 0
    expected = []
    for s in songs:
        for rec_id, _ in service.recommender.recommend([s.id], k=3)[s.id]:
            total += 1
            same += getattr(by_id[rec_id], attr) == getattr(s, attr)
        expected.append((counts[getattr(s, attr)] - 1) / (len(songs) - 1))
    return {"recomendaciones": total, "mismo": same / total if total else 0.0, "azar": float(np.mean(expected))}


def run_jamendo(cfg: dict, base: Path, log) -> tuple[dict, list[dict], list[dict]]:
    pp = TextPreprocessor()
    jamendo = load_jamendo(base / cfg["paths"]["jamendo"], languages=tuple(cfg["languages"]))
    upspotify = load_upspotify_csv(base / cfg["paths"]["upspotify"])
    log(f"JamendoLyrics: {len(jamendo)} canciones {dict(Counter(s.language for s in jamendo))} · "
        f"géneros {dict(Counter(s.genre for s in jamendo))}")
    own = {(normalize(s.title), normalize(s.artist)) for s in upspotify}
    overlap = [s.title for s in jamendo if (normalize(s.title), normalize(s.artist)) in own]
    log(f"UPSpotify (distractoras): {len(upspotify)} canciones · Jamendo ya presentes en UPSpotify: {len(overlap)}")

    cases = jamendo_cases(jamendo, cfg)
    log(f"consultas: {len(cases)} {dict(Counter(c['kind'] for c in cases))}")
    metrics, misses, timings = {"dataset": {"jamendo": len(jamendo), "upspotify": len(upspotify),
                                            "solapadas": overlap, "consultas": len(cases)}}, [], []
    settings = {"solo Jamendo": jamendo, "Jamendo + 2100 UPSpotify": jamendo + upspotify}
    for setting, songs in settings.items():
        service = build_search_service(songs, pp)
        ranked = run_cases(service, cases)
        metrics[setting] = {"canciones": len(songs), "busqueda": summarize_cases(ranked)}
        misses += [{"escenario": setting, **c} for c in ranked if c["rank"] is None or c["rank"] > 10]
        for kind, groups in metrics[setting]["busqueda"].items():
            g = groups[ALL]
            log(f"  [{setting}] {kind:<28} n={g['n']:4d}  R@1={g['recall@1']:.3f}  R@10={g['recall@10']:.3f}  "
                f"MRR={g['mrr']:.3f}  no encontrada={g['no_encontrada']:.3f}")
        if setting == "solo Jamendo":
            metrics[setting]["recomendacion"] = {"genero": _agreement(service, songs, "genre"),
                                                 "idioma": _agreement(service, songs, "language")}
            log(f"  [{setting}] recomendación: {metrics[setting]['recomendacion']}")
        timings += [{"escenario": setting, **t} for t in
                    _timings(service, songs, pp, cases, [s.id for s in jamendo], cfg["repetitions"], cfg["seed"])]
    return metrics, timings, misses


# ---------- MSD: musiXmatch + Last.fm ----------

def run_msd(cfg: dict, base: Path, log) -> tuple[dict, list[dict], list[dict]]:
    pp, rng = TextPreprocessor(), random.Random(cfg["seed"])
    paths = {k: base / v for k, v in cfg["paths"].items()}
    t0 = time.perf_counter()
    songs, tids = load_msd(paths["mxm"], paths["matches"])
    log(f"musiXmatch (test): {len(songs)} canciones con título · {time.perf_counter() - t0:.1f} s")
    id_by_tid = {t: i for i, t in tids.items()}
    t0 = time.perf_counter()
    sims = load_lastfm_similars(paths["lastfm"], keep=set(id_by_tid), min_score=cfg["lastfm_min_score"])
    log(f"Last.fm (test): {len(sims)} canciones con ≥ 1 similar dentro del corpus · {time.perf_counter() - t0:.1f} s")

    t0 = time.perf_counter()
    service = build_search_service(songs, pp)
    log(f"índices: {len(songs)} canciones · {time.perf_counter() - t0:.1f} s")

    sample = rng.sample(songs, min(cfg["sample_queries"], len(songs)))
    groups = title_group(songs)  # en 27 mil canciones muchos títulos se repiten ("Intro", versiones)
    cases = []
    for s in sample:
        cases.append({"kind": "título", "group": groups[s.id], "text": s.title, "target": s.id})
        cases.append({"kind": "título + artista", "group": groups[s.id], "text": f"{s.title} {s.artist}",
                      "target": s.id})
        words = bag_queries(s.lyrics, pp, cfg["bag_query_words"], f"{cfg['seed']}:{s.id}")
        if words:
            cases.append({"kind": f"palabras de la letra ({cfg['bag_query_words']})", "group": groups[s.id],
                          "text": words, "target": s.id})
    ranked = run_cases(service, cases)
    metrics = {"dataset": {"canciones": len(songs), "con_similares_lastfm": len(sims), "consultas": len(cases)},
               "busqueda": summarize_cases(ranked)}
    for kind, groups in metrics["busqueda"].items():
        g = groups[ALL]
        log(f"  {kind:<28} n={g['n']:4d}  R@1={g['recall@1']:.3f}  R@10={g['recall@10']:.3f}  "
            f"MRR={g['mrr']:.3f}  no encontrada={g['no_encontrada']:.3f}")

    seeds = rng.sample(sorted(sims), min(cfg["sample_recommendations"], len(sims)))
    by_id = {s.id: s for s in songs}
    by_artist, base_rng = songs_by_artist(songs), random.Random(cfg["seed"])
    hits, precisions, randoms, same_artist, n_rel, base_p, base_hit = [], [], [], [], [], [], []
    rel_same_artist = []
    for tid in seeds:
        sid = id_by_tid[tid]
        relevant = {id_by_tid[t] for t, _ in sims[tid]}
        recs = [i for i, _ in service.recommender.recommend([sid], k=3)[sid]]
        good = sum(i in relevant for i in recs)
        hits.append(good > 0)
        precisions.append(good / 3)
        randoms.append(random_precision_at_k(len(relevant), len(songs) - 1))
        same_artist.append(np.mean([by_id[i].artist == by_id[sid].artist for i in recs]) if recs else 0.0)
        n_rel.append(len(relevant))
        rel_same_artist.append(np.mean([by_id[i].artist == by_id[sid].artist for i in relevant]))
        base = same_artist_baseline(by_id[sid], by_artist, 3, base_rng)
        base_good = sum(i in relevant for i in base)
        base_p.append(base_good / 3)
        base_hit.append(base_good > 0)
    p3, rnd = float(np.mean(precisions)), float(np.mean(randoms))
    metrics["recomendacion"] = {"semillas": len(seeds), "similares_por_semilla_media": float(np.mean(n_rel)),
                                "hit@3": float(np.mean(hits)), "precision@3": p3,
                                "precision@3_azar": rnd, "mejora_sobre_azar": p3 / rnd if rnd else None,
                                "hit@3_azar": float(np.mean([1 - (1 - r) ** 3 for r in randoms])),
                                "recs_mismo_artista": float(np.mean(same_artist)),
                                "precision@3_mismo_artista_azar": float(np.mean(base_p)),
                                "hit@3_mismo_artista_azar": float(np.mean(base_hit)),
                                "similares_lastfm_mismo_artista": float(np.mean(rel_same_artist))}
    log(f"  recomendación vs Last.fm: {metrics['recomendacion']}")
    misses = [c for c in ranked if c["rank"] is None or c["rank"] > 10]
    timings = _timings(service, songs, pp, cases, [id_by_tid[t] for t in seeds], cfg["repetitions"], cfg["seed"])
    return metrics, timings, misses


RUNNERS = {"jamendo": run_jamendo, "msd": run_msd}
