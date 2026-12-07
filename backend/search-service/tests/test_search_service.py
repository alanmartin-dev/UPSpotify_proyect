import numpy as np
import pytest

from app.domain.models import NO_MATCH_MESSAGE, SongRecord
from app.infra.repositories import InMemorySongRepository
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.snippet import SnippetExtractor
from app.services.search_service import SearchService


def _song(i, title, lyrics, lang="es"):
    return SongRecord(id=i, title=title, artist=f"Artista {i}", album=None, genre="rock", year=2000,
                      duration_ms=200000, cover_url=None, preview_url=f"p{i}", external_url=None,
                      lyrics=lyrics, language=lang)


class FakeRetriever:
    """Scores fijos por id, para probar la lógica del servicio sin el índice real."""

    def __init__(self, scores_by_id):
        self.song_ids = list(scores_by_id)
        self._scores = np.array(list(scores_by_id.values()), dtype=float)
        self.calls = []

    def scores(self, query):
        self.calls.append(query)
        return self._scores


def _service(scores_by_id, songs=None, recommender=None):
    songs = songs or [_song(i, f"Canción {i}", f"letra {i}\nsegunda línea {i}") for i in scores_by_id]
    return SearchService(FakeRetriever(scores_by_id), TextPreprocessor(), InMemorySongRepository(songs),
                         SnippetExtractor(TextPreprocessor()), model_name="fake", recommender=recommender)


class FakeRecommender:
    """Recomienda por cada canción del top las que le indique el test."""

    def __init__(self, table):
        self.table, self.calls = table, []

    def recommend(self, top_ids, k=3):
        self.calls.append((list(top_ids), k))
        return {i: self.table.get(i, [])[:k] for i in top_ids}


def test_returns_exactly_k_results_sorted_by_score_descending():
    scores = {i: s for i, s in enumerate([0.1, 0.9, 0.0, 0.5, 0.3, 0.7, 0.2, 0.8, 0.4, 0.6, 0.05, 0.65])}
    result = _service(scores).search("algo", k=10)

    assert len(result.results) == 10
    got = [r.score for r in result.results]
    assert got == sorted(got, reverse=True)
    assert [r.song.id for r in result.results][:3] == [1, 7, 5]


def test_ties_are_broken_by_song_id_so_results_are_deterministic():
    result = _service({5: 0.5, 3: 0.5, 9: 0.5, 1: 0.9, 2: 0.0}).search("x", k=5)
    assert [r.song.id for r in result.results] == [1, 3, 5, 9]  # el 2 (score 0) no aparece


def test_songs_with_score_zero_are_never_returned():
    # Antes se rellenaba hasta 10 con canciones de score 0 (las de id más bajo): no comparten
    # ninguna palabra con la consulta, así que mostrarlas era engañoso.
    scores = {i: (0.8 if i == 7 else 0.0) for i in range(15)}
    result = _service(scores).search("algo", k=10)
    assert [r.song.id for r in result.results] == [7]
    assert result.no_match is False


class RecordingRepo(InMemorySongRepository):
    def __init__(self, songs):
        super().__init__(songs)
        self.calls = 0

    def get_many(self, ids):
        self.calls += 1
        return super().get_many(ids)


def test_no_song_related_gives_no_match_and_skips_the_database():
    songs = [_song(i, f"Canción {i}", "letra") for i in range(5)]
    repo = RecordingRepo(songs)
    svc = SearchService(FakeRetriever({i: 0.0 for i in range(5)}), TextPreprocessor(), repo,
                        SnippetExtractor(TextPreprocessor()), model_name="fake")

    result = svc.search("xyzqerty")

    assert result.no_match is True and result.results == []
    assert repo.calls == 0
    assert NO_MATCH_MESSAGE == "No se encontraron canciones relacionadas"


def test_empty_query_gives_no_match():
    assert _service({1: 0.0, 2: 0.0}).search("").no_match is True


def test_scores_are_in_zero_one_and_results_carry_song_data_and_snippet():
    songs = [_song(1, "Corazón roto", "Mi corazón está roto\nlinea dos\nlinea tres"), _song(2, "Otra", "nada\nmas")]
    result = _service({1: 0.7, 2: 0.1}, songs).search("corazón", k=2)

    top = result.results[0]
    assert top.song.title == "Corazón roto" and top.song.preview_url == "p1"
    assert top.snippet.startswith("Mi corazón está roto")
    assert all(0.0 <= r.score <= 1.0 for r in result.results)


def test_query_is_preprocessed_with_the_query_pipeline_and_metadata_is_reported():
    svc = _service({1: 0.2, 2: 0.1})
    result = svc.search("Corazones ROTOS", k=2)

    (query,) = svc.retriever.calls
    assert query.text == "Corazones ROTOS"
    assert query.terms == TextPreprocessor().query("Corazones ROTOS")
    assert query.full_terms == TextPreprocessor().query_all("Corazones ROTOS")
    assert result.query == "Corazones ROTOS"
    assert result.terms == TextPreprocessor().query("Corazones ROTOS")
    assert result.candidates == 2 and result.model == "fake" and result.took_ms >= 0


def test_k_larger_than_the_corpus_returns_every_song():
    assert len(_service({1: 0.2, 2: 0.1}).search("x", k=10).results) == 2


def test_each_result_carries_its_recommendations_with_song_data():
    songs = [_song(i, f"Canción {i}", f"letra {i}") for i in range(1, 9)]
    rec = FakeRecommender({1: [(5, 0.6), (6, 0.4), (7, 0.2)], 2: [(8, 0.3)]})
    repo = RecordingRepo(songs)
    svc = SearchService(FakeRetriever({1: 0.9, 2: 0.5, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0, 8: 0.0}),
                        TextPreprocessor(), repo, SnippetExtractor(TextPreprocessor()), model_name="fake",
                        recommender=rec)

    result = svc.search("algo", k=10)

    assert rec.calls == [([1, 2], 3)]
    assert list(result.related) == [1, 2]
    assert [(r.song.id, r.score) for r in result.related[1]] == [(5, 0.6), (6, 0.4), (7, 0.2)]
    assert result.related[1][0].song.title == "Canción 5"
    assert repo.calls == 1  # top + recomendaciones en una sola lectura


def test_no_match_has_no_recommendations():
    rec = FakeRecommender({})
    result = _service({1: 0.0, 2: 0.0}, recommender=rec).search("xyzqerty")
    assert result.no_match and result.related == {} and rec.calls == []


def test_without_recommender_related_is_empty():
    assert _service({1: 0.5}).search("x").related == {}


# --- Filtro de género (idea de Katsuro): lo elige quien busca, no se adivina con reglas ---

def _genre_service(scores_by_id, genres, recommender=None):
    songs = [SongRecord(id=i, title=f"Canción {i}", artist=f"A{i}", album=None, genre=genres[i], year=None,
                        duration_ms=None, cover_url=None, preview_url=None, external_url=None,
                        lyrics=f"letra {i}", language="es") for i in scores_by_id]
    return SearchService(FakeRetriever(scores_by_id), TextPreprocessor(), InMemorySongRepository(songs),
                         SnippetExtractor(TextPreprocessor()), model_name="fake", recommender=recommender)


G = {1: "rock", 2: "hiphop", 3: "rock", 4: "electronic"}


def test_genre_filter_keeps_only_songs_of_that_genre_in_cosine_order():
    result = _genre_service({1: 0.2, 2: 0.9, 3: 0.5, 4: 0.7}, G).search("x", genre="rock")
    assert [r.song.id for r in result.results] == [3, 1]


def test_without_genre_every_genre_competes():
    result = _genre_service({1: 0.2, 2: 0.9, 3: 0.5, 4: 0.7}, G).search("x")
    assert [r.song.id for r in result.results] == [2, 4, 3, 1]


def test_genre_all_means_no_filter():
    result = _genre_service({1: 0.2, 2: 0.9, 3: 0.5, 4: 0.7}, G).search("x", genre="all")
    assert [r.song.id for r in result.results] == [2, 4, 3, 1]


def test_genre_with_no_related_song_gives_no_match():
    result = _genre_service({1: 0.0, 2: 0.9, 3: 0.0, 4: 0.7}, G).search("x", genre="rock")
    assert result.no_match and result.results == []


def test_unknown_genre_is_rejected():
    with pytest.raises(ValueError, match="pop"):
        _genre_service({1: 0.5, 2: 0.5, 3: 0.5, 4: 0.5}, G).search("x", genre="pop")


def test_related_k_can_be_chosen_per_search():
    rec = FakeRecommender({1: [(5, 0.6), (6, 0.4), (7, 0.2)]})
    svc = _service({1: 0.9, 5: 0.0, 6: 0.0, 7: 0.0}, recommender=rec)
    assert len(svc.search("x", related_k=1).related[1]) == 1
    assert rec.calls[-1] == ([1], 1)
    svc.search("x")
    assert rec.calls[-1] == ([1], 3)  # por defecto, el del constructor


# --- Relevancia: cobertura de palabras + SEARCH_MIN_SCORE ------------------------------------------------


def _with_coverage(scores_by_id, coverage_by_id, min_score):
    svc = _service(scores_by_id)
    svc.coverage, svc.min_score = (lambda terms, song_id: coverage_by_id[song_id]), min_score
    return svc


def test_no_song_with_all_words_and_low_score_gives_no_match():
    # "papas con cuero": la mejor canción solo tiene 1 de 2 palabras y saca 0,075
    result = _with_coverage({1: 0.075, 2: 0.05}, {1: 0.5, 2: 0.5}, min_score=0.12).search("papas con cuero")
    assert result.no_match is True and result.results == []


def test_no_song_with_all_words_but_high_score_is_a_weak_match():
    result = _with_coverage({1: 0.20, 2: 0.05}, {1: 0.5, 2: 0.5}, min_score=0.12).search("algo raro")
    assert result.no_match is False and result.weak_match is True
    assert [r.song.id for r in result.results] == [1, 2]


def test_any_song_in_the_top_with_all_words_is_a_normal_match_even_with_low_score():
    # "vivo por amarte": puntaje bajo, pero hay canciones con las dos palabras
    result = _with_coverage({1: 0.08, 2: 0.06}, {1: 0.5, 2: 1.0}, min_score=0.12).search("vivo por amarte")
    assert result.no_match is False and result.weak_match is False


def test_min_score_zero_never_hides_results_only_marks_them_weak():
    result = _with_coverage({1: 0.01}, {1: 0.0}, min_score=0.0).search("algo")
    assert result.no_match is False and result.weak_match is True


def test_without_coverage_the_service_behaves_as_before():
    result = _service({1: 0.01}).search("algo")
    assert result.no_match is False and result.weak_match is False
