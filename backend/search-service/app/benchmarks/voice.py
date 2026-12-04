"""F7 — Evaluación de la búsqueda por voz con fragmentos reales de canciones.

El PDF pide buscar "tomando como entrada un fragmento de una canción". El `previewUrl` de iTunes es justo eso:
30 s de la canción con la música de fondo. Para cada fragmento: Whisper → texto → búsqueda TF-IDF de la F6 →
¿en qué puesto queda la canción de la que salió el audio? (mismas métricas que los benchmarks de la F5b).

No se mide WER: no se sabe qué parte de la letra suena en esos 30 s.
"""

import csv
import json
import random
import shutil
import statistics
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

from app.benchmarks.datasets import load_upspotify_csv
from app.benchmarks.metrics import rank_of, summarize_ranks
from app.benchmarks.pipeline import build_search_service
from app.nlp.preprocess import TextPreprocessor


def sample_by_genre(rows: list[dict], per_genre: int, seed: int) -> list[dict]:
    """`per_genre` canciones con preview por género, al azar con `seed` (reproducible)."""
    rng = random.Random(seed)
    out = []
    for genre in sorted({r["genre"] for r in rows}):
        pool = [r for r in rows if r["genre"] == genre and r["preview_url"]]
        out += rng.sample(pool, min(per_genre, len(pool)))
    return out


def evaluate_clips(service, clips: list[dict], transcriber, audio_of) -> list[dict]:
    """clips: {id, language, genre, ...}; audio_of(clip) → bytes. Añade texto, puesto e idioma detectado."""
    ids = np.asarray(service.retriever.song_ids)
    cases = []
    for clip in clips:
        audio = audio_of(clip)
        t0 = time.perf_counter()
        heard = transcriber.transcribe(audio)
        ms = (time.perf_counter() - t0) * 1000
        rank = None
        if heard.text:
            scores = np.clip(np.asarray(service.retriever.scores(service.build_query(heard.text)), dtype=float), 0, 1)
            rank = rank_of(scores, ids, clip["id"])
        cases.append({**clip, "text": heard.text, "detected": heard.language, "rank": rank,
                      "language_ok": heard.language == clip["language"], "empty": not heard.text,
                      "words": len(heard.text.split()), "transcribe_ms": ms})
    return cases


def summarize_voice(cases: list[dict]) -> dict:
    ms = [c["transcribe_ms"] for c in cases]
    return {**summarize_ranks([c["rank"] for c in cases]),
            "idioma_ok": float(np.mean([c["language_ok"] for c in cases])),
            "vacias": float(np.mean([c["empty"] for c in cases])),
            "palabras_media": float(np.mean([c["words"] for c in cases])),
            "transcribe_ms_media": statistics.fmean(ms),
            "transcribe_ms_desv": statistics.stdev(ms) if len(ms) > 1 else 0.0}


# ---------- experimento completo (python -m app.cli voice-eval <config>) ----------

def _read_rows(path: Path) -> list[dict]:
    csv.field_size_limit(10**8)
    with open(path, newline="", encoding="utf-8") as f:
        return [{"id": i, "title": r["title"], "artist": r["artist"], "genre": r["genre"], "language": r["language"],
                 "preview_url": r["preview_url"] or None, "external_id": r["external_id"]}
                for i, r in enumerate(csv.DictReader(f), 1)]  # mismos ids que load_upspotify_csv


def _download(clips: list[dict], folder: Path, log) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    missing = [c for c in clips if not (folder / f"{c['external_id']}.m4a").exists()]
    for c in missing:
        with urllib.request.urlopen(c["preview_url"], timeout=60) as r:
            (folder / f"{c['external_id']}.m4a").write_bytes(r.read())
    log(f"previews: {len(clips)} ({len(missing)} descargados ahora) en {folder}")


def _plot(results: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = list(results)
    x = np.arange(len(labels))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.5))
    for off, key, name in ((-0.2, "recall@1", "top 1"), (0.2, "recall@10", "top 10")):
        a1.bar(x + off, [results[k][key] for k in labels], 0.4, label=name)
    a1.set_xticks(x, labels, rotation=20, ha="right"), a1.set_ylim(0, 1), a1.legend()
    a1.set_title("¿La canción del fragmento aparece en…?")
    a2.bar(x, [results[k]["transcribe_ms_media"] / 1000 for k in labels],
           yerr=[results[k]["transcribe_ms_desv"] / 1000 for k in labels], capsize=4, color="tab:gray")
    a2.set_xticks(x, labels, rotation=20, ha="right"), a2.set_ylabel("s por fragmento de 30 s")
    a2.set_title("Tiempo de transcripción (media ± desv.)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def run_voice_eval(config_path: Path, base: Path) -> Path:
    from app.speech.whisper import WhisperTranscriber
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

    csv_path, previews = base / cfg["paths"]["upspotify"], base / cfg["paths"]["previews"]
    rows = _read_rows(csv_path)
    clips = sample_by_genre(rows, cfg["per_genre"], cfg["seed"])
    log(f"experimento {cfg['name']} · seed={cfg['seed']} · {len(clips)} fragmentos "
        f"({cfg['per_genre']} por género; es={sum(c['language'] == 'es' for c in clips)}, "
        f"en={sum(c['language'] == 'en' for c in clips)})")
    _download(clips, previews, log)
    service = build_search_service(load_upspotify_csv(csv_path), TextPreprocessor())
    audio_of = lambda c: (previews / f"{c['external_id']}.m4a").read_bytes()  # noqa: E731

    results, all_cases, timings = {}, [], []
    for conf in cfg["configs"]:
        langs = tuple(conf["languages"]) if conf.get("languages") else None
        label = f"{conf['model']} · vad={'sí' if conf['vad'] else 'no'} · idioma={'/'.join(langs) if langs else 'auto'}"
        t0 = time.perf_counter()
        stt = WhisperTranscriber(conf["model"], vad_filter=conf["vad"], languages=langs)
        load_ms = (time.perf_counter() - t0) * 1000
        cases = evaluate_clips(service, clips, stt, audio_of)
        summary = summarize_voice(cases)
        summary["por_idioma"] = {lang: summarize_voice([c for c in cases if c["language"] == lang])
                                 for lang in sorted({c["language"] for c in cases})}
        results[label] = summary
        all_cases += [{"config": label, **c} for c in cases]
        timings.append({"config": label, "carga_modelo_ms": round(load_ms, 1),
                        "transcribe_ms_media": round(summary["transcribe_ms_media"], 1),
                        "transcribe_ms_desv": round(summary["transcribe_ms_desv"], 1), "n": len(cases)})
        log(f"  {label:40s} top1 {summary['recall@1']:6.1%}  top10 {summary['recall@10']:6.1%}  "
            f"MRR {summary['mrr']:.3f}  idioma ok {summary['idioma_ok']:6.1%}  vacías {summary['vacias']:5.1%}  "
            f"{summary['transcribe_ms_media'] / 1000:5.2f} ± {summary['transcribe_ms_desv'] / 1000:.2f} s"
            f"  (carga {load_ms / 1000:.1f} s)")

    shutil.copy(config_path, out / "config.yaml")
    (out / "env.json").write_text(json.dumps(collect_env(), indent=2, ensure_ascii=False) + "\n")
    (out / "metrics.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    keys = ["config", "id", "title", "artist", "genre", "language", "detected", "rank", "words", "transcribe_ms", "text"]
    with open(out / "casos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader(), w.writerows(all_cases)
    with open(out / "timings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(timings[0]))
        w.writeheader(), w.writerows(timings)
    _plot(results, out / "voz.png")
    log(f"resultados → {out}")
    (out / "log.txt").write_text("\n".join(lines) + "\n")
    return out
