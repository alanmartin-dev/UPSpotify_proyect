import numpy as np

from app.domain.models import SongRecord
from app.infra.repositories import InMemorySongRepository
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.snippet import SnippetExtractor
from app.services.evaluation import evaluate_songs, pick_verse, song_rank
from app.services.search_service import SearchService


def _song(i, title, lyrics="una línea corta\nesta es una línea bastante larga del verso\nfin"):
    return SongRecord(id=i, title=title, artist=f"Artista {i}", album=None, genre="rock", year=None,
                      duration_ms=1, cover_url=None, preview_url="p", external_url=None, lyrics=lyrics, language="es")


class ByTitle:
    """Retriever falso: puntúa 1 a la canción cuyo título está en la consulta, y luego por id."""

    def __init__(self, songs):
        self.songs, self.song_ids = songs, [s.id for s in songs]

    def scores(self, query):
        return np.array([1.0 if s.title.lower() in query.text.lower() else 0.1 / s.id for s in self.songs])


def _service(songs):
    pp = TextPreprocessor()
    return SearchService(ByTitle(songs), pp, InMemorySongRepository(songs), SnippetExtractor(pp), "fake")


def test_song_rank_is_the_position_of_the_song_in_the_full_ranking():
    songs = [_song(1, "Amor"), _song(2, "Sol"), _song(3, "Luna")]
    svc = _service(songs)
    assert song_rank(svc, "luna", 3) == 1
    assert song_rank(svc, "nada que ver", 1) == 1  # 0.1/1 es el mayor de los empates bajos
    assert song_rank(svc, "nada que ver", 3) == 3


def test_pick_verse_is_reproducible_and_long_enough():
    song = _song(1, "x")
    assert pick_verse(song, seed=42) == pick_verse(song, seed=42) == "esta es una línea bastante larga del verso"
    assert pick_verse(_song(2, "x", lyrics="corta\nmuy corta"), seed=42) is None


def test_evaluate_songs_reports_hit_rates_and_the_misses():
    songs = [_song(i, f"Canción {chr(64 + i)}") for i in range(1, 13)]  # A..L: ningún título contiene a otro
    report = evaluate_songs(_service(songs), songs, kinds=("título",), seed=42)

    stats = report["título"]
    assert stats["n"] == 12 and stats["top1"] == 1.0 and stats["top10"] == 1.0
    assert stats["misses"] == []
