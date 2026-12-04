"""CLI:  python -m app.cli build | search "consulta" [--mode ...] | eval | serve"""
import argparse
import json
import sys
from pathlib import Path

from . import config
from .engine import MODES, Engine, load_songs


def _utf8_console():
    """Windows usa cp1252 por defecto y revienta con 'Í' o '→'."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def show(res):
    print(f"Consulta: {res['query']!r} · modo={res['mode']} · {len(res['results'])} resultados · {res['took_ms']} ms")
    intent = res.get("intent") or {}
    if intent.get("name"):
        print(f"Intención: {intent['name']} · géneros={intent.get('genres')}")
    if res["notice"]:
        print(f"Aviso: {res['notice']}")
    for r in res["results"]:
        mood = f", {r['mood']}" if r.get("mood") else ""
        print(f"{r['rank']:>2}. [{r['score']:.4f}] {r['title']} — {r['artist']} "
              f"({r['genre']}{mood}, {r['lang']})")
        for line in r["snippet"].splitlines():
            print("        │", line)
        for rec in r["recommendations"]:
            extra = " (relleno por género)" if rec.get("fallback") else ""
            print(f"        ↳ recomendada [{rec['score']:.4f}] {rec['title']} — "
                  f"{rec['artist']} ({rec['genre']}){extra}")


def main():
    _utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "search", "eval", "serve"])
    ap.add_argument("query", nargs="?")
    ap.add_argument("--mode", choices=MODES, default="hybrid")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--songs", type=Path, default=config.SONGS_CSV)
    ap.add_argument("--index", type=Path, default=config.INDEX_PATH)
    ap.add_argument("--queries", type=Path, help="CSV query,genre(s) para eval")
    ap.add_argument("--json", action="store_true", help="salida JSON (search)")
    ap.add_argument("--rebuild", action="store_true", help="reconstruye el índice antes de buscar/evaluar")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()

    if a.cmd == "build":
        eng = Engine.build(load_songs(a.songs), source=a.songs)
        eng.save(a.index)
        info = eng.info()
        print(f"Índice listo: {info['songs']} canciones · {info['artists']} artistas · "
              f"géneros={info['genres']} · embeddings={info['embedder']} → {a.index}")
    elif a.cmd == "search":
        if not a.query:
            ap.error("search requiere una consulta")
        res = Engine.load_or_build(a.songs, a.index, force=a.rebuild).search(a.query, a.mode, a.k)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            show(res)
    elif a.cmd == "eval":
        from .evaluate import run
        run(Engine.load_or_build(a.songs, a.index, force=a.rebuild), a.queries)
    else:
        import uvicorn
        uvicorn.run("app.api:app", host=a.host, port=a.port)


if __name__ == "__main__":
    main()
