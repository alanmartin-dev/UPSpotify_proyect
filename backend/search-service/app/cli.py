"""Punto de entrada de línea de comandos: python -m app.cli <comando>."""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def cmd_env(args: argparse.Namespace) -> int:
    from app.tools.env_info import collect_env

    data = json.dumps(collect_env(), indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(data + "\n", encoding="utf-8")
    print(data)
    return 0


def cmd_capture(args: argparse.Namespace) -> int:
    """Ejecuta un comando (o lee stdin) y guarda su salida como PNG (y opcionalmente .txt)."""
    from app.tools.capture import render_png

    command = [c for c in args.command if c != "--"]
    if command:
        proc = subprocess.run(command, capture_output=True, text=True)
        output, code = proc.stdout + proc.stderr, proc.returncode
        header = f"$ {' '.join(command)}\n"
    else:
        output, code, header = sys.stdin.read(), 0, ""
    print(output, end="")
    out = Path(args.out)
    render_png(header + output, out, title=args.title or out.stem)
    if args.txt:
        Path(args.txt).parent.mkdir(parents=True, exist_ok=True)
        Path(args.txt).write_text(header + output, encoding="utf-8")
    return code


def cmd_init_db(_: argparse.Namespace) -> int:
    from app.infra.db import init_db, make_engine

    init_db(make_engine())
    print("Esquema listo: songs, song_embeddings, search_log, experiment_runs")
    return 0


def cmd_build_dataset(args: argparse.Namespace) -> int:
    import time

    from app.ingest.build_dataset import DatasetConfig, build_dataset
    from app.ingest.http_cache import CachedHttp, httpx_transport
    from app.ingest.itunes import ItunesSource
    from app.ingest.lrclib import LrclibSource

    base = Path(args.config).resolve().parent.parent  # backend/
    cfg = DatasetConfig.from_yaml(Path(args.config), base)
    raw = base / "data" / "raw"
    transport = httpx_transport()
    itunes_http = CachedHttp(raw, "itunes", transport, min_interval_s=3.2)  # ~19 req/min (límite ~20)
    lrclib_http = CachedHttp(raw, "lrclib", transport, min_interval_s=0.25)

    t0 = time.perf_counter()
    stats = build_dataset(cfg, ItunesSource(itunes_http), LrclibSource(lrclib_http), log=print)
    elapsed = time.perf_counter() - t0
    print(f"\nCSV: {cfg.out_csv}  canciones={stats['songs_total']}  por género={stats['by_genre']}")
    print(f"idiomas={stats['by_language']}")
    print(f"descartes={stats['dropped']}")
    print(f"llamadas de red: itunes={itunes_http.network_calls} lrclib={lrclib_http.network_calls}  tiempo={elapsed:.1f} s")
    if args.repeat > 1:
        _check_reproducible(cfg, ItunesSource(itunes_http), LrclibSource(lrclib_http), args.repeat)
    return 0


def _check_reproducible(cfg, music, lyrics, n: int) -> None:
    """Reconstruye n veces (desde caché) y compara el sha256 del CSV con la primera corrida."""
    import hashlib
    import statistics
    import time

    from app.ingest.build_dataset import build_dataset

    ref = hashlib.sha256(cfg.out_csv.read_bytes()).hexdigest()
    times, same = [], []
    print(f"\nReproducibilidad: seed={cfg.seed}  N={n}  sha256 referencia={ref[:16]}…")
    for i in range(n):
        t0 = time.perf_counter()
        build_dataset(cfg, music, lyrics)
        times.append((time.perf_counter() - t0) * 1000)
        digest = hashlib.sha256(cfg.out_csv.read_bytes()).hexdigest()
        same.append(digest == ref)
        print(f"  corrida {i + 1}: {times[-1]:8.1f} ms  sha256={digest[:16]}…  {'idéntico' if same[-1] else 'DISTINTO'}")
    print(f"  {sum(same)}/{n} idénticas · media={statistics.mean(times):.1f} ms · desv={statistics.stdev(times):.1f} ms")


def cmd_dataset_report(args: argparse.Namespace) -> int:
    from app.ingest.dataset_report import write_report

    for f in write_report(Path(args.csv), Path(args.out)):
        print(f)
    return 0


def cmd_dataset_audit(args: argparse.Namespace) -> int:
    from app.ingest.audit import run_audit

    return 0 if run_audit(Path(args.csv), args.previews, args.seed) else 1


def cmd_load_songs(args: argparse.Namespace) -> int:
    from app.infra.db import init_db, make_engine
    from app.ingest.load_songs import load_songs

    engine = make_engine()
    init_db(engine)
    result = load_songs(engine, Path(args.csv))
    print(f"Corpus → tabla songs ({args.csv}): " + "  ".join(f"{k}={v}" for k, v in result.items()))
    return 0


def cmd_preprocess(args: argparse.Namespace) -> int:
    from app.infra.db import make_engine
    from app.nlp.preprocess import TextPreprocessor
    from app.nlp.preprocess_songs import preprocess_songs

    result = preprocess_songs(make_engine(), TextPreprocessor(), reprocess_all=args.all)
    print("Preprocesamiento → songs.clean_text: " + "  ".join(f"{k}={v}" for k, v in result.items()))
    return 0


def _songs_from_csv(path: str) -> list[dict]:
    import csv

    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def cmd_nlp_steps(args: argparse.Namespace) -> int:
    from app.nlp.preprocess import TextPreprocessor

    pp = TextPreprocessor()
    for stage, value in pp.steps(args.text, args.lang).items():
        print(f"{stage:14s} {value}")
    print(f"{'consulta':14s} {pp.query(args.text)}   (stems es ∪ en, como se procesa una búsqueda)")
    return 0


def cmd_nlp_report(args: argparse.Namespace) -> int:
    from app.nlp.nlp_report import write_report
    from app.nlp.preprocess import TextPreprocessor

    for f in write_report(_songs_from_csv(args.csv), TextPreprocessor(), Path(args.out)):
        print(f)
    return 0


MODELS_DIR = "/workspace/models"


def cmd_index(args: argparse.Namespace) -> int:
    import time

    from app.infra.db import make_engine
    from app.retrieval.build_index import build_index

    t0 = time.perf_counter()
    r = build_index(make_engine(), Path(args.out))
    print(f"Índice TF-IDF → {args.out}/tfidf.npz + tfidf.json")
    print(f"  canciones={r['n_docs']}  términos={r['n_terms']}  valores no nulos={r['nnz']}  "
          f"densidad={r['density']:.4%}  pendientes de preprocesar={r['pending_preprocess']}")
    print(f"  corpus sha256={r['corpus_sha256'][:16]}…  tiempo={(time.perf_counter() - t0) * 1000:.0f} ms")
    return 0


def cmd_tfidf_explain(args: argparse.Namespace) -> int:
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.infra.db import make_engine
    from app.infra.orm import Song
    from app.retrieval.tfidf import TfidfIndex

    idx = TfidfIndex.load(Path(args.models))
    n = idx.meta["n_docs"]
    for term in args.terms:
        if term not in idx.vocabulary:
            print(f"'{term}': no está en el vocabulario (escribe el término ya preprocesado, p. ej. 'rot' para 'roto')")
            continue
        col = idx.vocabulary[term]
        df, idf = int(idx.df[col]), float(idx.idf[col])
        print(f"'{term}': df={df} de {n} canciones · idf=log10({n}/{df})={idf:.4f}")
        column = idx.matrix.getcol(col).tocoo()
        top = sorted(zip(column.data, column.row), reverse=True)[: args.top]
        with Session(make_engine()) as s:
            titles = dict(s.execute(select(Song.id, Song.title + " — " + Song.artist)
                                    .where(Song.id.in_([idx.song_ids[r] for _, r in top]))).all())
        for weight, row in top:
            print(f"    peso={weight:.4f}  {titles.get(idx.song_ids[row], idx.song_ids[row])}")
    return 0


def cmd_tfidf_report(args: argparse.Namespace) -> int:
    from app.retrieval.tfidf import TfidfIndex
    from app.retrieval.tfidf_report import write_report

    for f in write_report(TfidfIndex.load(Path(args.models)), Path(args.out)):
        print(f)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli", description="UPSpotify search-service")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("env", help="specs de la PC y versiones (JSON)")
    p.add_argument("--out", help="ruta del env.json")
    p.set_defaults(func=cmd_env)

    p = sub.add_parser("capture", help="captura la salida de un comando como PNG")
    p.add_argument("--out", required=True, help="ruta del .png")
    p.add_argument("--txt", help="ruta opcional para guardar la salida en texto plano")
    p.add_argument("--title", default="")
    p.add_argument("command", nargs=argparse.REMAINDER, help="-- <comando> (vacío = lee stdin)")
    p.set_defaults(func=cmd_capture)

    p = sub.add_parser("init-db", help="crea pgvector y las tablas (idempotente)")
    p.set_defaults(func=cmd_init_db)

    p = sub.add_parser("build-dataset", help="F1: descarga iTunes + LRCLIB y genera canciones.csv")
    p.add_argument("--config", default="/workspace/data/seeds.yaml")
    p.add_argument("--repeat", type=int, default=1, help="reconstruye N veces más y verifica que el CSV sea idéntico")
    p.set_defaults(func=cmd_build_dataset)

    p = sub.add_parser("dataset-report", help="gráficos descriptivos de canciones.csv")
    p.add_argument("--csv", default="/workspace/data/canciones.csv")
    p.add_argument("--out", required=True, help="carpeta de salida de los PNG")
    p.set_defaults(func=cmd_dataset_report)

    p = sub.add_parser("dataset-audit", help="verifica las invariantes de canciones.csv (exit 1 si falla)")
    p.add_argument("--csv", default="/workspace/data/canciones.csv")
    p.add_argument("--previews", type=int, default=10, help="nº de previewUrl a comprobar en red (0 = ninguno)")
    p.add_argument("--seed", type=int, default=42)
    p.set_defaults(func=cmd_dataset_audit)

    p = sub.add_parser("load-songs", help="sincroniza canciones.csv con la tabla songs (idempotente)")
    p.add_argument("--csv", default="/workspace/data/canciones.csv")
    p.set_defaults(func=cmd_load_songs)

    p = sub.add_parser("preprocess", help="F2: llena songs.clean_text (solo pendientes; --all recalcula todo)")
    p.add_argument("--all", action="store_true")
    p.set_defaults(func=cmd_preprocess)

    p = sub.add_parser("nlp-steps", help="muestra cada etapa del preprocesamiento sobre un texto")
    p.add_argument("text")
    p.add_argument("--lang", choices=["es", "en"], default="es")
    p.set_defaults(func=cmd_nlp_steps)

    p = sub.add_parser("nlp-report", help="estadísticas y gráficos del preprocesamiento del corpus")
    p.add_argument("--csv", default="/workspace/data/canciones.csv")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_nlp_report)

    p = sub.add_parser("index", help="F3: construye el índice TF-IDF desde songs.clean_text")
    p.add_argument("--out", default=MODELS_DIR)
    p.set_defaults(func=cmd_index)

    p = sub.add_parser("tfidf-explain", help="df, idf y canciones con más peso de uno o más términos")
    p.add_argument("terms", nargs="+")
    p.add_argument("--top", type=int, default=5)
    p.add_argument("--models", default=MODELS_DIR)
    p.set_defaults(func=cmd_tfidf_explain)

    p = sub.add_parser("tfidf-report", help="gráficos del idf del índice")
    p.add_argument("--models", default=MODELS_DIR)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_tfidf_report)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
