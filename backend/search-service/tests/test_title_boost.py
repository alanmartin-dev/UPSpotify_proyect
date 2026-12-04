import numpy as np
import pytest

from app.domain.models import Query
from app.nlp.preprocess import TextPreprocessor
from app.retrieval.tfidf import TfidfIndex
from app.retrieval.title_boost import TitleBoostedRetriever

pp = TextPreprocessor()


class Fixed:
    def __init__(self, ids, scores):
        self.song_ids, self._s = ids, np.array(scores, dtype=float)
        self.received = []

    def scores(self, terms):
        self.received.append(terms)
        return self._s


def _q(text):
    return Query(text=text, terms=pp.query(text), full_terms=pp.query_all(text))


def test_score_is_alpha_times_document_plus_rest_times_title():
    r = TitleBoostedRetriever(Fixed([1, 2], [0.5, 0.2]), Fixed([1, 2], [0.0, 1.0]), alpha=0.9)
    assert r.scores(_q("x")) == pytest.approx([0.45, 0.28])
    assert r.song_ids == [1, 2]


def test_document_gets_content_terms_and_title_gets_every_word():
    doc, title = Fixed([1], [0]), Fixed([1], [0])
    TitleBoostedRetriever(doc, title, alpha=0.9).scores(_q("lose yourself"))
    assert doc.received == [pp.query("lose yourself")]           # sin stopwords: 'yourself' fuera
    assert title.received == [pp.query_all("lose yourself")]     # título completo: 'yourself' dentro
    assert "en:yourself" in title.received[0] and "en:yourself" not in doc.received[0]


def test_rejects_indexes_that_are_not_aligned_song_by_song():
    with pytest.raises(ValueError):
        TitleBoostedRetriever(Fixed([1, 2], [0, 0]), Fixed([2, 1], [0, 0]), alpha=0.9)


def test_alpha_must_be_between_zero_and_one():
    with pytest.raises(ValueError):
        TitleBoostedRetriever(Fixed([1], [0]), Fixed([1], [0]), alpha=1.5)


def test_query_all_keeps_stopwords_with_both_stemmers():
    assert pp.query_all("Only You", bigrams=False) == ["es:only", "es:you", "en:onli", "en:you"]
    assert pp.query_all("lose yourself", bigrams=False)[-1] == "en:yourself"


def test_title_terms_are_the_title_part_of_the_song_document():
    title = pp.title_terms("Only You", "en")
    assert title == ["en:onli", "en:you", "en:onli_you"]
    assert pp.song_document("Only You", "Yazoo", "letra", "en")[:3] == title


def test_a_title_match_lifts_the_song_above_a_lyrics_only_match():
    # 'numb' aparece mucho en la letra de A, pero B se llama "Numb"
    docs = [["en:progresso", "en:numb", "en:numb", "en:numb"],
            ["en:numb", "en:linkin", "en:park", "en:tire", "en:want", "en:feel", "en:lost"]]
    titles = [["en:progresso"], ["en:numb"]]
    doc_idx, title_idx = TfidfIndex.fit(docs, [1, 2]), TfidfIndex.fit(titles, [1, 2])
    assert doc_idx.scores(["en:numb"]).argmax() == 0
    assert TitleBoostedRetriever(doc_idx, title_idx, alpha=0.9).scores(_q("numb")).argmax() == 1


def test_index_can_be_saved_and_loaded_under_another_name(tmp_path):
    idx = TfidfIndex.fit([["a"], ["b"]], [1, 2])
    idx.save(tmp_path, corpus_sha256="x", name="tfidf_title")
    assert (tmp_path / "tfidf_title.npz").exists() and (tmp_path / "tfidf_title.json").exists()
    assert TfidfIndex.load(tmp_path, name="tfidf_title").song_ids == [1, 2]
