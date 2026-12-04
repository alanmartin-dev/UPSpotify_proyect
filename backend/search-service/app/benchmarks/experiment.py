"""`python -m app.cli experiment experiments/configs/<exp>.yaml`: un experimento reproducible.

Salida en experiments/results/<nombre>/<timestamp>/: config.yaml, env.json, metrics.json, timings.csv,
fallos.csv, log.txt, figuras; y una fila en la tabla experiment_runs (si la BD está disponible).
"""

import csv
import json
import random
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

from app.benchmarks.runner import ALL, RUNNERS
from app.tools.env_info import collect_env


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("")
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _search_blocks(metrics: dict) -> dict[str, dict]:
    """{título del bloque: {tipo de consulta: {grupo: resumen}}} para graficar."""
    if "busqueda" in metrics:
        return {"MSD (musiXmatch)": metrics["busqueda"]}
    return {k: v["busqueda"] for k, v in metrics.items() if isinstance(v, dict) and "busqueda" in v}


def plot_search(metrics: dict, out: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    blocks = _search_blocks(metrics)
    fig, axes = plt.subplots(1, len(blocks), figsize=(6.5 * len(blocks), 4.2), squeeze=False)
    for ax, (title, kinds) in zip(axes[0], blocks.items()):
        labels = list(kinds)
        x = np.arange(len(labels))
        for j, (metric, color) in enumerate((("recall@1", "#4c72b0"), ("recall@10", "#55a868"), ("mrr", "#c44e52"))):
            values = [kinds[k][ALL][metric] for k in labels]
            bars = ax.bar(x + (j - 1) * 0.26, values, 0.26, label=metric, color=color)
            ax.bar_label(bars, fmt="%.2f", fontsize=7)
        ax.set_xticks(x, [label.replace(" (", "\n(") for label in labels], fontsize=8)
        ax.set_ylim(0, 1.08)
        ax.set_title(title, fontsize=10)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=8)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def plot_recommendation(metrics: dict, out: Path) -> Path | None:
    """MSD: nuestras 3 recomendaciones vs Last.fm, frente al azar y a 3 del mismo artista al azar."""
    rec = metrics.get("recomendacion")
    if not rec or "hit@3" not in rec:
        return None
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = ["azar", "TF-IDF coseno\n(nuestro)", "mismo artista\nal azar"]
    series = {"hit@3": [rec["hit@3_azar"], rec["hit@3"], rec["hit@3_mismo_artista_azar"]],
              "precision@3": [rec["precision@3_azar"], rec["precision@3"], rec["precision@3_mismo_artista_azar"]]}
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(names))
    for j, ((metric, values), color) in enumerate(zip(series.items(), ("#4c72b0", "#dd8452"))):
        bars = ax.bar(x + (j - 0.5) * 0.36, values, 0.36, label=metric, color=color)
        ax.bar_label(bars, fmt="%.3f", fontsize=8)
    ax.set_xticks(x, names)
    ax.set_title(f"Recomendación vs similares de Last.fm ({rec['semillas']} canciones semilla)", fontsize=10)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def _save_run(name: str, cfg: dict, metrics: dict, env: dict, started: datetime, log) -> None:
    try:
        from sqlalchemy.orm import Session

        from app.infra.db import make_engine
        from app.infra.orm import ExperimentRun

        with Session(make_engine()) as s:
            s.add(ExperimentRun(name=name, seed=cfg["seed"], git_commit=env.get("git_commit"), params=cfg,
                                metrics=metrics, env=env, started_at=started,
                                finished_at=datetime.now(timezone.utc)))
            s.commit()
        log("fila guardada en experiment_runs")
    except Exception as exc:  # la BD es opcional para reproducir el experimento
        log(f"experiment_runs no disponible ({type(exc).__name__}); resultados solo en disco")


def run_experiment(config_path: Path, base: Path) -> Path:
    config_path = Path(config_path)
    if not config_path.exists():  # rutas relativas a backend/, como en la documentación
        config_path = base / config_path
    cfg = yaml.safe_load(config_path.read_text())
    random.seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    started = datetime.now(timezone.utc)
    out = base / "experiments" / "results" / cfg["name"] / started.strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def log(msg: str) -> None:
        print(msg, flush=True)
        lines.append(msg)

    log(f"experimento {cfg['name']} · seed={cfg['seed']} · N={cfg['repetitions']} · {started.isoformat(timespec='seconds')}")
    env = collect_env()
    metrics, timings, misses = RUNNERS[cfg["dataset"]](cfg, base, log)
    for t in timings:
        log(f"  tiempo · {t.get('escenario', '')} {t['operacion']}: {t['media_ms']:.3f} ± {t['desv_ms']:.3f} ms (N={t['n']})")

    shutil.copy(config_path, out / "config.yaml")
    (out / "env.json").write_text(json.dumps(env, indent=2, ensure_ascii=False) + "\n")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n")
    _write_csv(out / "timings.csv", timings)
    _write_csv(out / "fallos.csv", misses)
    plot_search(metrics, out / "busqueda.png")
    plot_recommendation(metrics, out / "recomendacion.png")
    _save_run(cfg["name"], cfg, metrics, env, started, log)
    log(f"resultados → {out}")
    (out / "log.txt").write_text("\n".join(lines) + "\n")
    return out
