"""TermCoverage: fracción de palabras de la consulta presentes en una canción (por idioma, sin bigramas)."""

from app.retrieval.coverage import TermCoverage
from app.retrieval.tfidf import TfidfIndex


def _index():
    docs = [["es:cuer", "es:noch"], ["es:pap", "es:cuer", "es:pap_cuer"], ["en:papa", "en:love"]]
    return TfidfIndex.fit(docs, song_ids=[10, 20, 30])


def test_all_words_present_gives_one():
    assert TermCoverage(_index())(["es:pap", "es:cuer", "es:pap_cuer", "en:papa", "en:cuero"], 20) == 1.0


def test_partial_and_best_language_wins():
    cov = TermCoverage(_index())
    terms = ["es:pap", "es:cuer", "es:pap_cuer", "en:papa", "en:cuero", "en:papa_cuero"]
    assert cov(terms, 10) == 0.5   # solo "cuero" (es)
    assert cov(terms, 30) == 0.5   # solo "papa" (en)


def test_bigrams_do_not_count_and_unknown_song_is_zero():
    cov = TermCoverage(_index())
    assert cov(["es:noch_luz"], 10) == 0.0   # solo bigramas: ninguna palabra que contar
    assert cov(["es:cuer"], 999) == 0.0
