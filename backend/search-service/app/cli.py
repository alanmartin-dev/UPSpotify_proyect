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
        Path(args.out).write_text(data + "\n")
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
        Path(args.txt).write_text(header + output)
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

    return list(csv.DictReader(open(path, encoding="utf-8")))


def cmd_nlp_steps(args: argparse.Namespace) -> int:
    from app.nlp.preprocess import TextPreprocessor

    pp = TextPreprocessor()
    for stage, value in pp.steps(args.text, args.lang).items():
        print(f"{stage:14s} {value}")
    print(f"{'consulta':14s} {pp.query(args.text)}   (stems es ∪ en con prefijo + bigramas, como se procesa una búsqueda)")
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
    print(f"Índices TF-IDF → {args.out}/tfidf, tfidf_title, tfidf_char (.npz + .json) y exact_texts.json")
    print(f"  canciones={r['n_docs']}  términos={r['n_terms']}  char_ngrams={r['n_char_terms']}  "
          f"valores no nulos={r['nnz']}  densidad={r['density']:.4%}  pendientes={r['pending_preprocess']}")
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
            print(f"'{term}': no está en el vocabulario (escribe el término ya preprocesado, con su idioma: p. ej. 'es:rot' para 'roto')")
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


def cmd_embed(args: argparse.Namespace) -> int:
    import time

    from app.infra.db import init_db, make_engine
    from app.retrieval.embeddings import build_embeddings

    engine = make_engine()
    init_db(engine)
    t0 = time.perf_counter()
    r = build_embeddings(engine, model_name=args.model, batch_size=args.batch_size)
    print(f"Embeddings → tabla song_embeddings ({r['model']})")
    print(f"  total={r['total']}  calculados={r['computed']}  omitidos={r['skipped']}  tiempo={time.perf_counter() - t0:.1f} s")
    return 0


def make_tfidf_search_service(models_dir: str = MODELS_DIR):
    """Composición de dependencias de la búsqueda (el único lugar que conoce las clases concretas).

    - Si existen `tfidf_char.npz` y `exact_texts.json`, usa HybridRetriever (3 ramas léxicas).
    - Si además existen embeddings en `song_embeddings` y está instalado `sentence-transformers`,
      activa automáticamente la 4.ª rama semántica (SBERT) en búsqueda y recomendaciones.
    - Si aún no se reconstruye el índice, cae limpiamente a TitleBoostedRetriever.
    """
    import os

    from app.infra.db import make_engine
    from app.infra.repositories import PostgresSongRepository
    from app.nlp.preprocess import TextPreprocessor
    from app.retrieval.embeddings import DEFAULT_EMBEDDING_MODEL, EmbeddingIndex
    from app.retrieval.hybrid import (
        DEFAULT_EXACT_BONUS,
        DEFAULT_SEMANTIC_W_CHAR,
        DEFAULT_SEMANTIC_W_WORD,
        DEFAULT_W_CHAR,
        DEFAULT_W_SEMANTIC,
        DEFAULT_W_WORD,
        EXACT_TEXTS_FILE,
        HybridRetriever,
        load_exact_texts,
    )
    from app.retrieval.recommender import TfidfRecommender
    from app.retrieval.snippet import SnippetExtractor
    from app.retrieval.tfidf import TfidfIndex
    from app.retrieval.title_boost import DEFAULT_ALPHA, TitleBoostedRetriever
    from app.services.search_service import SearchService

    pp = TextPreprocessor()
    engine = make_engine()
    models, songs = Path(models_dir), PostgresSongRepository(engine)
    document = TfidfIndex.load(models)

    semantic = None
    emb_model = os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
    try:
        semantic = EmbeddingIndex.load_from_db(engine, document.song_ids, model_name=emb_model)
    except Exception:
        semantic = None

    if (models / "tfidf_char.npz").exists() and (models / EXACT_TEXTS_FILE).exists():
        char_index = TfidfIndex.load(models, name="tfidf_char")
        _, exact_texts = load_exact_texts(models)
        retriever = HybridRetriever(document, char_index, exact_texts=exact_texts, semantic=semantic)
        if semantic is not None:
            model_name = (
                f"hybrid-ensemble · word={DEFAULT_SEMANTIC_W_WORD} · char3-5={DEFAULT_SEMANTIC_W_CHAR} "
                f"· sbert={DEFAULT_W_SEMANTIC} · exact=+{DEFAULT_EXACT_BONUS}"
            )
        else:
            model_name = (
                f"hybrid-lexical · word={DEFAULT_W_WORD} · char3-5={DEFAULT_W_CHAR} · exact=+{DEFAULT_EXACT_BONUS}"
            )
    else:
        retriever = TitleBoostedRetriever(document, TfidfIndex.load(models, name="tfidf_title"), alpha=DEFAULT_ALPHA)
        model_name = f"tfidf-cosine · título α={DEFAULT_ALPHA}"

    recommender = TfidfRecommender(
        document,
        genres=songs.genres(),
        artists=songs.artists(),
        max_per_artist=1,
        semantic_matrix=semantic.matrix if semantic is not None else None,
    )
    return SearchService(retriever, pp, songs, SnippetExtractor(pp), model_name=model_name, recommender=recommender)


def cmd_search(args: argparse.Namespace) -> int:
    service = make_tfidf_search_service(args.models)
    try:
        result = service.search(args.query, k=args.k, genre=args.genre)
    except ValueError as e:
        print(e)
        return 2
    print(f"Consulta: {result.query!r}" + (f" · género={args.genre}" if args.genre else "") + f" → términos {result.terms}")
    print(f"Modelo: {result.model} · {result.candidates} candidatas · {result.took_ms:.1f} ms\n")
    if result.no_match:
        from app.domain.models import NO_MATCH_MESSAGE

        print(f"{NO_MATCH_MESSAGE} (ninguna palabra de la consulta aparece en el corpus).")
        return 0
    if len(result.results) < args.k:
        print(f"{len(result.results)} canciones relacionadas (las demás no comparten ninguna palabra con la consulta).\n")
    for pos, r in enumerate(result.results, 1):
        print(f"{pos:2d}. [{r.score:.4f}] {r.song.title} — {r.song.artist} ({r.song.genre}, {r.song.language})")
        for line in r.snippet.split("\n"):
            print(f"        │ {line}")
        for rel in result.related.get(r.song.id, []):
            print(f"        ↳ recomendada [{rel.score:.4f}] {rel.song.title} — {rel.song.artist} ({rel.song.genre})")
    return 0


def _all_songs(service):
    return list(service.songs.get_many(list(service.retriever.song_ids)).values())


def _resolve_song(service, ref: str):
    """Canción por id o por texto (título/artista, sin importar mayúsculas)."""
    songs = _all_songs(service)
    if ref.isdigit():
        return [s for s in songs if s.id == int(ref)]
    needle = ref.casefold()
    exact = [s for s in songs if s.title.casefold() == needle]
    return exact or [s for s in songs if needle in s.title.casefold() or needle in s.artist.casefold()]


def cmd_songs(args: argparse.Namespace) -> int:
    from sqlalchemy import or_, select
    from sqlalchemy.orm import Session

    from app.infra.db import make_engine
    from app.infra.orm import Song

    pattern = f"%{args.text}%"
    with Session(make_engine()) as s:
        rows = s.execute(select(Song.id, Song.title, Song.artist, Song.genre, Song.language)
                         .where(or_(Song.title.ilike(pattern), Song.artist.ilike(pattern)))
                         .order_by(Song.artist, Song.title).limit(args.limit)).all()
    for r in rows:
        print(f"{r.id:5d}  {r.title} — {r.artist}  ({r.genre}, {r.language})")
    print(f"\n{len(rows)} canciones" + (" (límite alcanzado: usa --limit)" if len(rows) == args.limit else ""))
    return 0


def cmd_check_song(args: argparse.Namespace) -> int:
    from app.services.evaluation import KINDS, query_for, song_rank

    service = make_tfidf_search_service(args.models)
    matches = _resolve_song(service, args.song)
    if len(matches) != 1:
        print(f"{len(matches)} canciones coinciden con {args.song!r}; usa el id (python -m app.cli songs \"{args.song}\"):")
        for s in matches[:15]:
            print(f"  {s.id:5d}  {s.title} — {s.artist}")
        return 1
    song = matches[0]
    print(f"Canción: [{song.id}] {song.title} — {song.artist} ({song.genre}, {song.language})\n")
    for kind in KINDS:
        text = query_for(song, kind, args.seed)
        if text is None:
            print(f"  {kind:17s} (la letra no tiene una línea de ≥ 6 palabras)")
            continue
        rank = song_rank(service, text, song.id)
        mark = "✅ top 1" if rank == 1 else ("✅ top 10" if rank <= 10 else "❌ fuera del top 10")
        print(f"  {kind:17s} puesto {rank:4d}  {mark:20s} consulta: {text!r}")
    if args.show:
        print()
        for pos, r in enumerate(service.search(song.title).results, 1):
            print(f"  {pos:2d}. [{r.score:.4f}] {r.song.title} — {r.song.artist}{'   ← esta' if r.song.id == song.id else ''}")
    return 0


def cmd_corpus_eval(args: argparse.Namespace) -> int:
    import json
    import random
    import time

    from app.services.evaluation import evaluate_songs

    service = make_tfidf_search_service(args.models)
    songs = sorted(_all_songs(service), key=lambda s: s.id)
    if args.sample:
        songs = random.Random(args.seed).sample(songs, args.sample)
    t0 = time.perf_counter()
    report = evaluate_songs(service, songs, seed=args.seed)
    print(f"Evaluación sobre {len(songs)} canciones de tu corpus (seed {args.seed}, {service.model_name}) · "
          f"{time.perf_counter() - t0:.1f} s\n")
    print(f"  {'consulta':17s} {'n':>5s} {'top 1':>7s} {'top 10':>7s} {'MRR':>6s}  fuera del top 10")
    for kind, st in report.items():
        print(f"  {kind:17s} {st['n']:5d} {st['top1']:7.1%} {st['top10']:7.1%} {st['mrr']:6.3f}  {len(st['misses'])}")
    for kind, st in report.items():
        if st["misses"]:
            print(f"\n  Peores por {kind} (puesto · canción · consulta):")
            for m in st["misses"][: args.show]:
                print(f"    {m['rank']:5d} · {m['title']} — {m['artist']} · {m['query'][:60]!r}")
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


def cmd_experiment(args: argparse.Namespace) -> int:
    from app.benchmarks.experiment import run_experiment

    run_experiment(Path(args.config), Path(args.base))
    return 0


def cmd_voice_eval(args: argparse.Namespace) -> int:
    from app.benchmarks.voice import run_voice_eval

    run_voice_eval(Path(args.config), Path(args.base))
    return 0


def cmd_benchmark_download(args: argparse.Namespace) -> int:
    from app.benchmarks.download import download_all

    download_all(Path(args.out))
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

    p = sub.add_parser("index", help="F3: construye los índices TF-IDF (letra, título, char 3-5) y exact_texts")
    p.add_argument("--out", default=MODELS_DIR)
    p.set_defaults(func=cmd_index)

    from app.retrieval.embeddings import DEFAULT_EMBEDDING_MODEL

    p = sub.add_parser("embed", help="F8: calcula y guarda embeddings SBERT en song_embeddings (idempotente)")
    p.add_argument("--model", default=DEFAULT_EMBEDDING_MODEL)
    p.add_argument("--batch-size", type=int, default=64)
    p.set_defaults(func=cmd_embed)

    p = sub.add_parser("tfidf-explain", help="df, idf y canciones con más peso de uno o más términos")
    p.add_argument("terms", nargs="+")
    p.add_argument("--top", type=int, default=5)
    p.add_argument("--models", default=MODELS_DIR)
    p.set_defaults(func=cmd_tfidf_explain)

    p = sub.add_parser("tfidf-report", help="gráficos del idf del índice")
    p.add_argument("--models", default=MODELS_DIR)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_tfidf_report)

    p = sub.add_parser("search", help="F4: top k canciones por coseno TF-IDF con fragmento de letra")
    p.add_argument("query")
    p.add_argument("--k", type=int, default=10)
    p.add_argument("--genre", help="solo canciones de este género (rock, hiphop, electronic; all = sin filtro)")
    p.add_argument("--models", default=MODELS_DIR)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("songs", help="lista canciones del corpus por título o artista")
    p.add_argument("text")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_songs)

    p = sub.add_parser("check-song", help="¿en qué puesto queda una canción buscada por título, título+artista y verso?")
    p.add_argument("song", help="id o título/artista")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--show", action="store_true", help="muestra también el top 10 buscando su título")
    p.add_argument("--models", default=MODELS_DIR)
    p.set_defaults(func=cmd_check_song)

    p = sub.add_parser("corpus-eval", help="evalúa la búsqueda sobre las canciones del corpus")
    p.add_argument("--sample", type=int, default=0, help="0 = todas")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--show", type=int, default=10, help="cuántas canciones fuera del top 10 listar por tipo")
    p.add_argument("--out", help="guardar el informe completo en JSON")
    p.add_argument("--models", default=MODELS_DIR)
    p.set_defaults(func=cmd_corpus_eval)

    p = sub.add_parser("benchmark-download", help="F9: descarga JamendoLyrics y MSD (musiXmatch + Last.fm) y verifica sha256")
    p.add_argument("--out", default="/workspace/data/raw/benchmarks")
    p.set_defaults(func=cmd_benchmark_download)

    p = sub.add_parser("experiment", help="F9: ejecuta un experimento reproducible desde su YAML")
    p.add_argument("config")
    p.add_argument("--base", default="/workspace", help="carpeta backend/ (rutas del YAML relativas a ella)")
    p.set_defaults(func=cmd_experiment)

    p = sub.add_parser("voice-eval", help="F7: fragmentos de iTunes → Whisper → búsqueda (top 1 / top 10 / tiempos)")
    p.add_argument("config")
    p.add_argument("--base", default="/workspace", help="carpeta backend/ (rutas del YAML relativas a ella)")
    p.set_defaults(func=cmd_voice_eval)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
