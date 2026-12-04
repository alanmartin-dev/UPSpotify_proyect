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


@pytest.fixture(scope="module")
def searches():
    import random

    from app.cli import _all_songs, make_tfidf_search_service

    service = make_tfidf_search_service(str(MODELS))
    songs = sorted(_all_songs(service), key=lambda s: s.id)
    return [service.search(s.title) for s in random.Random(42).sample(songs, 200)]


def test_every_result_gets_three_recommendations_outside_the_top_and_without_repeats(searches):
    for result in searches:
        top = {r.song.id for r in result.results}
        recs = [rel.song.id for r in result.results for rel in result.related[r.song.id]]
        assert all(len(result.related[r.song.id]) == 3 for r in result.results)
        assert not top & set(recs)
        assert len(recs) == len(set(recs))


def test_recommendations_are_ordered_and_related(searches):
    for result in searches:
        for items in result.related.values():
            scores = [rel.score for rel in items]
            assert scores == sorted(scores, reverse=True) and all(0 < s <= 1 for s in scores)
