import numpy as np
import pytest

from app.retrieval.recommender import TfidfRecommender
from app.retrieval.tfidf import TfidfIndex

#  id  términos                 relación
DOCS = {
    1: ["amor", "sol"],           # 7 es idéntica a 1 → coseno 1
    2: ["amor", "sol", "mar"],
    3: ["amor", "luna"],
    4: ["sol", "mar"],
    5: ["luna", "noche"],
    6: ["guitarra"],              # no comparte nada con nadie → coseno 0 con todas
    7: ["amor", "sol"],
    8: ["mar", "noche"],
}


@pytest.fixture()
def rec():
    idx = TfidfIndex.fit(list(DOCS.values()), list(DOCS))
    return TfidfRecommender(idx)


def _cos(rec, a, b):
    m = rec.index.matrix
    ia, ib = rec.index.song_ids.index(a), rec.index.song_ids.index(b)
    return float((m.getrow(ia) @ m.getrow(ib).T).toarray()[0, 0])


def test_recommends_the_three_most_similar_by_cosine(rec):
    recs = rec.recommend([1], k=3)[1]
    ids = [i for i, _ in recs]
    assert ids[0] == 7 and recs[0][1] == pytest.approx(1.0)
    assert len(recs) == 3
    assert [s for _, s in recs] == sorted([s for _, s in recs], reverse=True)
    assert all(s == pytest.approx(_cos(rec, 1, i)) for i, s in recs)


def test_never_recommends_a_song_from_the_top_or_the_song_itself(rec):
    recs = rec.recommend([1, 7], k=3)
    for seed, items in recs.items():
        assert all(i not in (1, 7) for i, _ in items)


def _expected(rec, seed, excluded, k=3):
    cands = [(i, _cos(rec, seed, i)) for i in DOCS if i not in excluded and i != seed]
    return [i for i, s in sorted((c for c in cands if c[1] > 1e-12), key=lambda c: (-c[1], c[0]))[:k]]


def test_the_first_result_chooses_first_and_groups_never_repeat(rec):
    recs = rec.recommend([1, 2], k=3)
    first = _expected(rec, 1, excluded={1, 2})
    second = _expected(rec, 2, excluded={1, 2, *first})
    assert [i for i, _ in recs[1]] == first
    assert [i for i, _ in recs[2]] == second
    flat = [i for items in recs.values() for i, _ in items]
    assert len(flat) == len(set(flat))


def test_only_songs_with_cosine_above_zero_are_recommended(rec):
    assert rec.recommend([6], k=3) == {6: []}
    recs = rec.recommend([5], k=3)[5]
    assert all(s > 0 for _, s in recs)


def test_ties_are_broken_by_song_id():
    idx = TfidfIndex.fit([["luna", "noche"], ["luna"], ["luna"], ["noche"]], [10, 30, 20, 40])
    recs = TfidfRecommender(idx).recommend([10], k=3)[10]
    # idf: luna = log10(4/3) = 0,125 · noche = log10(4/2) = 0,301 → d10 = (luna 0,383, noche 0,924)
    # coseno(10, 40 "noche") = 0,924 · coseno(10, 20 "luna") = coseno(10, 30 "luna") = 0,383 (empate)
    assert [i for i, _ in recs] == [40, 20, 30]
    assert np.isclose(recs[1][1], recs[2][1])


def test_result_order_follows_the_top_order(rec):
    assert list(rec.recommend([2, 1, 5], k=3)) == [2, 1, 5]


# --- Mismo género primero (idea de Alan): el coseno ordena, el género decide qué se mira antes ---

GENRES = {1: "rock", 2: "pop", 3: "rock", 4: "pop", 5: "rock", 6: "rock", 7: "pop", 8: "rock"}


@pytest.fixture()
def rec_by_genre():
    return TfidfRecommender(TfidfIndex.fit(list(DOCS.values()), list(DOCS)), genres=GENRES)


def test_same_genre_songs_come_first_even_with_lower_cosine(rec_by_genre):
    # Por coseno puro el 1 recomendaría 7 (pop, idéntica) y 2 (pop); el único rock relacionado es el 3.
    two = [i for i, _ in rec_by_genre.recommend([1], k=2)[1]]
    assert 3 in two  # sin género serían 7 y 2 (pop); con género entra el 3 (rock) aunque su coseno sea menor


def test_other_genres_only_fill_the_remaining_places_and_the_list_is_shown_by_cosine(rec_by_genre):
    recs = rec_by_genre.recommend([1], k=3)[1]
    assert [i for i, _ in recs] == [7, 2, 3]  # elegidas: 3 (rock) + las 2 mejores del resto; mostradas por coseno
    assert [s for _, s in recs] == sorted([s for _, s in recs], reverse=True)


def test_genre_preference_keeps_the_no_repeat_and_cosine_rules(rec_by_genre):
    recs = rec_by_genre.recommend([1, 2, 5], k=3)
    flat = [i for items in recs.values() for i, _ in items]
    assert len(flat) == len(set(flat)) and not set(flat) & {1, 2, 5}
    assert all(s > 0 for items in recs.values() for _, s in items)
    assert rec_by_genre.recommend([6], k=3) == {6: []}  # coseno 0 con todas: ni siquiera el género lo salva


def test_without_genres_the_recommender_is_pure_cosine(rec):
    assert rec.recommend([1], k=3)[1][0][0] == 7
