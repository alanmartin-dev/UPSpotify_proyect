"""Evaluación para la sección de Experimentos: precisión de género, MRR y tiempos por modo (tabla Markdown)."""
import csv
import re
from statistics import mean

from .engine import MODES


def _expected(row):
    raw = row.get("genres") or row.get("genre") or ""
    return {g.strip() for g in re.split(r"[|,;]", raw) if g.strip()}


def run(engine, queries_csv):
    with open(queries_csv, encoding="utf-8-sig", newline="") as f:
        queries = [(r["query"], _expected(r)) for r in csv.DictReader(f)]
    print(f"\n{len(queries)} consultas · el género se usa SOLO como métrica de relevancia\n")
    print("| Modo | Resultados/consulta | P@10 género | P@3 recomendaciones | MRR | ms/consulta |")
    print("|---|---|---|---|---|---|")
    for mode in MODES:
        p10, p3, mrrs, ms, n = [], [], [], [], []
        for q, expected in queries:
            r = engine.search(q, mode)
            ms.append(r["took_ms"])
            n.append(len(r["results"]))
            if r["results"]:
                p10.append(mean(x["genre"] in expected for x in r["results"]))
                first = next((x["rank"] for x in r["results"] if x["genre"] in expected), None)
                mrrs.append(1.0 / first if first else 0.0)
            for x in r["results"]:
                if x["recommendations"]:
                    p3.append(mean(c["genre"] in expected for c in x["recommendations"]))
        f = lambda v: f"{mean(v):.2f}" if v else "—"
        print(f"| {mode} | {f(n)} | {f(p10)} | {f(p3)} | {f(mrrs)} | {f(ms)} |")
    print("\nP@10 = proporción del top 10 que pertenece a algún género esperado. "
          "P@3 = proporción de recomendaciones del mismo conjunto. "
          "MRR = posición del primer acierto.")
