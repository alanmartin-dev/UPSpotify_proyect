import math
import random

import numpy as np
import pytest

from app.retrieval.tfidf import TfidfIndex
from tests import script_oracle as script

# Mini corpus calculado a mano (N = 3):
#   d0 = amor amor dolor      d1 = amor vida      d2 = vida vida vida sol
#   df:  amor 2 · dolor 1 · sol 1 · vida 2
#   idf = log10(3/df):  amor = vida = 0.176091 · dolor = sol = 0.477121
#   wtf = 1 + log10(tf):  tf 2 → 1.301030 · tf 3 → 1.477121
#   d0: amor 1.301030·0.176091 = 0.229100, dolor 0.477121 → norma 0.529275 → (0.432857, 0.901463)
#   d1: amor 0.176091, vida 0.176091 → (0.707107, 0.707107)
#   d2: vida 1.477121·0.176091 = 0.260108, sol 0.477121 → norma 0.543416 → (0.478654, 0.878004)
DOCS = [["amor", "amor", "dolor"], ["amor", "vida"], ["vida", "vida", "vida", "sol"]]
IDS = [10, 20, 30]


@pytest.fixture()
def index():
    return TfidfIndex.fit(DOCS, IDS)


def _weights(index, row):
    vec = index.matrix.getrow(row)
    return {index.terms[c]: v for c, v in zip(vec.indices, vec.data)}


def test_vocabulary_df_and_idf_match_the_hand_calculation(index):
    assert index.terms == ["amor", "dolor", "sol", "vida"]
    assert index.df.tolist() == [2, 1, 1, 2]
    assert index.idf == pytest.approx([0.176091, 0.477121, 0.477121, 0.176091], abs=1e-6)


def test_document_vectors_match_the_hand_calculation(index):
    assert _weights(index, 0) == pytest.approx({"amor": 0.432857, "dolor": 0.901463}, abs=1e-6)
    assert _weights(index, 1) == pytest.approx({"amor": 0.707107, "vida": 0.707107}, abs=1e-6)
    assert _weights(index, 2) == pytest.approx({"vida": 0.478654, "sol": 0.878004}, abs=1e-6)


def test_document_vectors_are_unit_length(index):
    norms = np.sqrt(index.matrix.multiply(index.matrix).sum(axis=1)).A1
    assert norms == pytest.approx([1, 1, 1])


def test_query_is_weighted_with_the_same_formula_and_ignores_unknown_terms(index):
    scores = index.scores(["amor", "palabra-que-no-existe"])
    assert scores == pytest.approx([0.432857, 0.707107, 0.0], abs=1e-6)


def test_query_without_known_terms_scores_zero_everywhere(index):
    assert index.scores(["nada", "de", "esto"]).tolist() == [0, 0, 0]


def test_a_document_is_most_similar_to_itself(index):
    for row, doc in enumerate(DOCS):
        scores = index.scores(doc)
        assert scores[row] == pytest.approx(1.0)
        assert scores.argmax() == row


def test_scores_are_cosines_between_zero_and_one(index):
    scores = index.scores(["amor", "vida", "sol", "dolor", "dolor"])
    assert ((scores >= 0) & (scores <= 1)).all()


def test_term_in_every_document_has_zero_idf():
    idx = TfidfIndex.fit([["oh", "amor"], ["oh", "vida"], ["oh"]], [1, 2, 3])
    assert idx.idf[idx.terms.index("oh")] == 0


def test_empty_document_stays_a_zero_vector():
    idx = TfidfIndex.fit([["amor"], [], ["vida"]], [1, 2, 3])
    assert idx.matrix.getrow(1).nnz == 0
    assert idx.scores(["amor"])[1] == 0


def test_matches_the_pure_list_version_of_the_script_on_a_random_corpus():
    rng = random.Random(42)
    words = [f"w{i}" for i in range(40)]
    docs = [[rng.choice(words) for _ in range(rng.randint(5, 30))] for _ in range(25)]
    idx = TfidfIndex.fit(docs, list(range(25)))

    vocab = sorted({w for d in docs for w in d})
    bg = script.bag_words(vocab, docs)
    unit = script.vectores_unitarios(script.tf_idf(script.weight_tf(bg),
                                                   script.inverse_document_frecuency(bg, script.document_frecuency(bg))))
    expected_cosine = np.array(script.coseno_vectorial(unit))

    got_cosine = np.clip((idx.matrix @ idx.matrix.T).toarray(), 0, 1)
    assert idx.terms == vocab
    assert np.allclose(got_cosine, expected_cosine, atol=1e-12)
    assert np.allclose(idx.matrix.toarray().T, np.array(unit), atol=1e-12)


def test_save_and_load_round_trip_gives_identical_scores(index, tmp_path):
    index.save(tmp_path, corpus_sha256="abc")
    loaded = TfidfIndex.load(tmp_path)

    assert loaded.song_ids == IDS and loaded.terms == index.terms
    assert loaded.scores(["amor", "sol"]).tolist() == index.scores(["amor", "sol"]).tolist()
    assert (tmp_path / "tfidf.npz").exists() and (tmp_path / "tfidf.json").exists()
    assert loaded.meta["corpus_sha256"] == "abc"
    assert math.isclose(loaded.meta["n_docs"], 3)
