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

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
