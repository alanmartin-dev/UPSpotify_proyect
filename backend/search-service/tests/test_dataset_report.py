import csv

from app.ingest.build_dataset import CSV_COLUMNS
from app.ingest.dataset_report import write_report

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in CSV_COLUMNS})


def test_write_report_creates_one_png_per_chart(tmp_path):
    rows = [
        {"genre": "rock", "language": "en", "seed_artist": "A", "lyrics": "a b c d", "year": "2001"},
        {"genre": "rock", "language": "es", "seed_artist": "B", "lyrics": "a b", "year": "1990"},
        {"genre": "hiphop", "language": "en", "seed_artist": "C", "lyrics": "a b c d e f", "year": ""},
    ]
    src = tmp_path / "canciones.csv"
    _write_csv(src, rows)

    files = write_report(src, tmp_path / "img")

    assert {f.name for f in files} == {
        "dataset-genero-idioma.png", "dataset-artistas.png", "dataset-longitud-letras.png", "dataset-anios.png",
    }
    assert all(f.read_bytes()[:8] == PNG_MAGIC for f in files)
