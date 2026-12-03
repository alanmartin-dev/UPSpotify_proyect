"""Tests sobre el CORPUS REAL (data/canciones.csv cargado en Postgres + models/).

No corren con `pytest` a secas (son lentos y necesitan los datos): `pytest -m corpus`.
Los umbrales son el piso medido en la F4 con las 2100 canciones; si un cambio los rompe, la
búsqueda empeoró.
"""

from pathlib import Path

import pytest

MODELS = Path("/workspace/models")
pytestmark = [pytest.mark.corpus,
              pytest.mark.skipif(not (MODELS / "tfidf_title.json").exists(), reason="falta el índice: app.cli index")]


@pytest.fixture(scope="module")
def report():
    from app.cli import _all_songs, make_tfidf_search_service
    from app.services.evaluation import evaluate_songs

    service = make_tfidf_search_service(str(MODELS))
    return evaluate_songs(service, sorted(_all_songs(service), key=lambda s: s.id), seed=42)


def test_every_song_is_evaluated(report):
    assert report["título"]["n"] == 2100


def test_searching_by_title_finds_the_song_in_the_top_10(report):
    assert report["título"]["top10"] >= 0.99


def test_searching_by_title_and_artist_finds_the_song_in_the_top_10(report):
    assert report["título + artista"]["top10"] >= 0.99


def test_searching_by_a_verse_of_the_lyrics_finds_the_song_in_the_top_10(report):
    assert report["verso"]["top10"] >= 0.78
