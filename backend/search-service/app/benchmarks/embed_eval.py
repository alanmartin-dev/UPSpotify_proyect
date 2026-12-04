"""F8 — TF-IDF (literal 2) frente a embeddings (MiniLM = BERT, Qwen3-Embedding = LLM) con las mismas consultas.

Mismo protocolo que la F5b/F9: cada consulta sale de UNA canción y se mide su puesto (R@1, R@10, MRR).
- corpus (2100): título, título + artista, verso (seed 42, `evaluation.query_for`)
- versos en el otro idioma de su canción (los 346 de la F5b, mismo detector por stopwords)
- JamendoLyrics es/en: solo y con las 2100 como distractoras (los vectores de Jamendo se calculan al vuelo)
- consultas sin relación con el corpus: su mejor coseno sirve para fijar `min_score` de cada modelo
- recomendación: % del mismo género · tiempos de consulta (warm-up + N repeticiones)
"""

import csv
import json
import shutil
import statistics
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

from app.benchmarks.metrics import summarize_ranks
from app.benchmarks.runner import _agreement, _timed, jamendo_cases, run_cases, summarize_cases
from app.services.evaluation import KINDS, query_for

CROSS_KIND = "verso en el otro idioma"


@lru_cache(maxsize=1)
def _stopwords_by_language() -> dict[str, frozenset]:
    from nltk.corpus import stopwords

    from app.nlp.preprocess import _strip_accents

    return {lang: frozenset(_strip_accents(w) for w in stopwords.words(name))
            for lang, name in (("es", "spanish"), ("en", "english"))}


def stopword_language(line: str, default: str) -> str:
    """Idioma con más stopwords propias en la línea; empate → `default` (el de la canción). Criterio de la F5b."""
    from app.nlp.preprocess import normalize

    words = normalize(line).split()
    hits = {lang: sum(w in sw for w in words) for lang, sw in _stopwords_by_language().items()}
    return default if hits["es"] == hits["en"] else max(hits, key=hits.get)


def cross_language_verses(songs, detect=stopword_language, min_words: int = 6) -> list[dict]:
    """Líneas distintas con ≥ `min_words` palabras cuyo idioma no es el de su canción."""
    cases = []
    for s in songs:
        for line in dict.fromkeys(line.strip() for line in s.lyrics.splitlines()):
            if len(line.split()) >= min_words and (lang := detect(line, s.language)) != s.language:
                cases.append({"kind": CROSS_KIND, "group": f"{s.language}→{lang}", "text": line, "target": s.id})
    return cases


def corpus_cases(songs, seed: int) -> list[dict]:
    return [{"kind": kind, "group": s.language, "text": text, "target": s.id}
            for kind in KINDS for s in songs if (text := query_for(s, kind, seed)) is not None]


def top1_scores(service, texts: list[str]) -> list[float]:
    """Mejor coseno del corpus para cada consulta (0 si ninguna canción se parece)."""
    out = []
    for t in texts:
        scores = np.clip(np.asarray(service.retriever.scores(service.build_query(t)), dtype=float), 0, 1)
        out.append(float(scores.max()) if scores.size else 0.0)
    return out


def target_scores(service, cases: list[dict]) -> list[float]:
    """Coseno de la canción correcta en cada consulta real (lo que un umbral no debe cortar)."""
    ids = np.asarray(service.retriever.song_ids)
    return [float(np.clip(service.retriever.scores(service.build_query(c["text"])), 0, 1)[ids == c["target"]][0])
            for c in cases]


# ---------- composición ----------

def embed_service(songs, index, embedder, label: str):
    from app.embeddings.index import EmbeddingRetriever
    from app.infra.repositories import InMemorySongRepository
    from app.nlp.preprocess import TextPreprocessor
    from app.retrieval.recommender import TfidfRecommender
    from app.retrieval.snippet import SnippetExtractor
    from app.services.search_service import SearchService

    repo, pp = InMemorySongRepository(songs), TextPreprocessor()
    return SearchService(EmbeddingRetriever(index, embedder), pp, repo, SnippetExtractor(pp),
                         model_name=label, recommender=TfidfRecommender(index, genres=repo.genres()))


def _index_for(songs, base_index, embedder, batch: int):
    """Índice de `songs`: filas de la BD para las que ya tienen vector, el resto se codifica ahora."""
    from app.embeddings.index import EmbeddingIndex, embedding_text

    pos = {sid: i for i, sid in enumerate(base_index.song_ids)}
    missing = [s for s in songs if s.id not in pos]
    extra = embedder.encode_documents([embedding_text(s) for s in missing], batch_size=batch) if missing else None
    extra_pos = {s.id: i for i, s in enumerate(missing)}
    rows = [base_index.matrix[pos[s.id]] if s.id in pos else extra[extra_pos[s.id]] for s in songs]
    return EmbeddingIndex(np.stack(rows), [s.id for s in songs], embedder.model_name)


# ---------- experimento (python -m app.cli embed-eval <config>) ----------

def _flat(summary: dict) -> dict:
    return {kind: groups["todas"] for kind, groups in summary.items()}


def run_embed_eval(config_path: Path, base: Path) -> Path:
    from app.benchmarks.datasets import load_jamendo
    from app.benchmarks.pipeline import build_search_service
    from app.embeddings.model import MODELS, SentenceTransformerEmbedder
    from app.embeddings.store import load_index
    from app.infra.db import make_engine
    from app.infra.repositories import PostgresSongRepository
    from app.nlp.preprocess import TextPreprocessor
    from app.tools.env_info import collect_env

    config_path = Path(config_path) if Path(config_path).exists() else base / config_path
    cfg = yaml.safe_load(config_path.read_text())
    started = datetime.now(timezone.utc)
    out = base / "experiments" / "results" / cfg["name"] / started.strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def log(msg: str) -> None:
        print(msg, flush=True)
        lines.append(msg)

    engine = make_engine()
    repo = PostgresSongRepository(engine)
    corpus = sorted(repo.get_many(list(repo.genres())).values(), key=lambda s: s.id)
    jamendo = load_jamendo(base / cfg["paths"]["jamendo"], languages=tuple(cfg["languages"]))
    seed, reps = cfg["seed"], cfg["repetitions"]
    sets = {"corpus": corpus_cases(corpus, seed), "otro idioma": cross_language_verses(corpus, min_words=cfg["min_verse_words"]),
            "jamendo": jamendo_cases(jamendo, cfg)}
    log(f"experimento {cfg['name']} · seed={seed} · corpus {len(corpus)} canciones · Jamendo {len(jamendo)} · "
        + " · ".join(f"{k}: {len(v)} consultas" for k, v in sets.items()))
    nonsense = cfg["out_of_domain"]

    pp = TextPreprocessor()
    tfidf = {"corpus": build_search_service(corpus, pp), "solo Jamendo": build_search_service(jamendo, pp),
             "Jamendo + 2100": build_search_service(jamendo + corpus, pp)}
    variants = [("TF-IDF (literal 2)", None, None)]
    for v in cfg["models"]:
        spec = MODELS[v["key"]]
        prompt = {"song": spec.query_prompt, "none": None}.get(v.get("prompt", "song"), v.get("prompt"))
        variants.append((v["label"], spec, prompt))

    metrics, timings, all_cases, thresholds = {}, [], [], []
    loaded = {}
    for label, spec, prompt in variants:
        if spec is None:
            services = tfidf
        else:
            if spec.key not in loaded:
                loaded[spec.key] = (SentenceTransformerEmbedder(spec), load_index(engine, spec.hf_id))
            embedder, db_index = loaded[spec.key]
            embedder.query_prompt = prompt
            j_index = _index_for(jamendo + corpus, db_index, embedder, cfg["batch"])
            services = {"corpus": embed_service(corpus, db_index, embedder, label),
                        "solo Jamendo": embed_service(jamendo, _index_for(jamendo, j_index, embedder, cfg["batch"]),
                                                      embedder, label),
                        "Jamendo + 2100": embed_service(jamendo + corpus, j_index, embedder, label)}
        res = {}
        for name, key, cases in (("corpus", "corpus", sets["corpus"]), ("otro idioma", "corpus", sets["otro idioma"]),
                                 ("solo Jamendo", "solo Jamendo", sets["jamendo"]),
                                 ("Jamendo + 2100", "Jamendo + 2100", sets["jamendo"])):
            ranked = run_cases(services[key], cases)
            res[name] = _flat(summarize_cases(ranked))
            all_cases += [{"modelo": label, "escenario": name, **c} for c in ranked]
            for kind, g in res[name].items():
                log(f"  [{label}] {name:<15} {kind:<26} n={g['n']:4d}  R@1={g['recall@1']:.3f}  "
                    f"R@10={g['recall@10']:.3f}  MRR={g['mrr']:.3f}  no encontrada={g['no_encontrada']:.3f}")
        svc = services["corpus"]
        res["por grupo (otro idioma)"] = {g: summary for g, summary in
                                          summarize_cases(run_cases(svc, sets["otro idioma"]))[CROSS_KIND].items()}
        res["recomendacion mismo genero"] = _agreement(svc, corpus, "genre")
        noise = top1_scores(svc, nonsense)
        real = target_scores(svc, [c for c in sets["corpus"] if c["kind"] == "verso"])
        res["umbral"] = {"sin_relacion_max": max(noise), "sin_relacion_media": statistics.fmean(noise),
                         "real_p05": float(np.percentile(real, 5)), "real_p01": float(np.percentile(real, 1))}
        thresholds += [{"modelo": label, "tipo": "sin relación", "consulta": q, "score": s} for q, s in zip(nonsense, noise)]
        thresholds += [{"modelo": label, "tipo": "verso real (canción correcta)", "consulta": "", "score": s} for s in real]
        sample = [c["text"] for c in sets["corpus"]][::max(1, len(sets["corpus"]) // 100)][:100]
        times = _timed(lambda: [svc.retriever.scores(svc.build_query(t)) for t in sample], reps)
        per = [t / len(sample) for t in times]
        res["consulta_ms"] = {"media": statistics.fmean(per), "desv": statistics.stdev(per) if len(per) > 1 else 0.0}
        timings.append({"modelo": label, "operacion": f"consulta → coseno con {len(corpus)} canciones", "n": reps,
                        "media_ms": res["consulta_ms"]["media"], "desv_ms": res["consulta_ms"]["desv"],
                        "por": len(sample)})
        log(f"  [{label}] recomendación mismo género {res['recomendacion mismo genero']['mismo']:.1%} · "
            f"sin relación máx {res['umbral']['sin_relacion_max']:.3f} · verso real p05 {res['umbral']['real_p05']:.3f} · "
            f"consulta {res['consulta_ms']['media']:.1f} ± {res['consulta_ms']['desv']:.1f} ms")
        metrics[label] = res

    shutil.copy(config_path, out / "config.yaml")
    (out / "env.json").write_text(json.dumps(collect_env(), indent=2, ensure_ascii=False) + "\n")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n")
    _csv(out / "casos.csv", all_cases, ["modelo", "escenario", "kind", "group", "target", "rank", "text"])
    _csv(out / "timings.csv", timings, list(timings[0]))
    _csv(out / "umbral.csv", thresholds, ["modelo", "tipo", "score", "consulta"])
    _plot(metrics, thresholds, out)
    log(f"resultados → {out}")
    (out / "log.txt").write_text("\n".join(lines) + "\n")
    return out


def _csv(path: Path, rows: list[dict], keys: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader(), w.writerows(rows)


def _plot(metrics: dict, thresholds: list[dict], out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = list(metrics)
    panels = [("corpus", k) for k in KINDS] + [("otro idioma", CROSS_KIND), ("Jamendo + 2100", "verso")]
    fig, ax = plt.subplots(figsize=(13, 4.8))
    x, w = np.arange(len(panels)), 0.8 / len(labels)
    for i, label in enumerate(labels):
        ax.bar(x + (i - (len(labels) - 1) / 2) * w, [metrics[label][s][k]["recall@1"] for s, k in panels], w, label=label)
    ax.set_xticks(x, [f"{s}\n{k}" for s, k in panels]), ax.set_ylim(0, 1), ax.set_ylabel("top 1 (R@1)")
    ax.set_title("¿La canción correcta queda primera?"), ax.legend(fontsize=8)
    fig.tight_layout(), fig.savefig(out / "comparacion.png", dpi=130), plt.close(fig)

    fig, axes = plt.subplots(1, len(labels), figsize=(4 * len(labels), 3.6), sharey=False)
    for ax, label in zip(np.atleast_1d(axes), labels):
        for tipo, color in (("verso real (canción correcta)", "tab:green"), ("sin relación", "tab:red")):
            vals = [t["score"] for t in thresholds if t["modelo"] == label and t["tipo"] == tipo]
            ax.hist(vals, bins=30, range=(0, 1), alpha=0.6, color=color, label=tipo, density=True)
        ax.set_title(label, fontsize=9), ax.set_xlabel("coseno")
    np.atleast_1d(axes)[0].legend(fontsize=7)
    fig.tight_layout(), fig.savefig(out / "umbral.png", dpi=130), plt.close(fig)
