"""F8 — Evaluación TF-IDF vs embeddings: los versos escritos en el otro idioma de su canción (F5b: 346)."""

from app.benchmarks.embed_eval import cross_language_verses, stopword_language, top1_scores
from app.domain.models import SongRecord
from tests.test_embeddings import _service


def _song(i, lyrics, language):
    return SongRecord(id=i, title=f"t{i}", artist="a", album=None, genre="rock", year=None, duration_ms=None,
                      cover_url=None, preview_url=None, external_url=None, lyrics=lyrics, language=language)


def test_cross_language_verses_are_long_lines_detected_in_the_other_language():
    songs = [_song(1, "yo no quiero volver a verte nunca\nI will never ever see you again\nI will never ever see you again\ncorta", "es"),
             _song(2, "I have been waiting all my life\nte estuve esperando toda la vida", "en")]
    detect = lambda line, default: "en" if line.startswith("I ") else "es"  # noqa: E731
    cases = cross_language_verses(songs, detect, min_words=6)
    assert [(c["target"], c["text"], c["group"]) for c in cases] == [
        (1, "I will never ever see you again", "es→en"), (2, "te estuve esperando toda la vida", "en→es")]
    assert all(c["kind"] == "verso en el otro idioma" for c in cases)


def test_line_language_is_the_one_with_more_stopwords_and_ties_keep_the_song_language():
    """El mismo criterio de la F5b con el que salieron los 346 versos."""
    assert stopword_language("I will never ever see you again", "es") == "en"
    assert stopword_language("te estuve esperando toda la vida", "en") == "es"
    assert stopword_language("rock rock rock", "es") == "es"


def test_top1_score_of_out_of_domain_queries():
    service, _ = _service()
    texts = ["corazón roto de amor en la ciudad", "zzzz qqqq"]
    out = top1_scores(service, texts)
    best = [float(service.retriever.scores(service.build_query(t)).max()) for t in texts]
    assert out == best and out[0] > out[1]
