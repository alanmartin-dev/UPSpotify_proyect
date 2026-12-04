import json

from app.nlp.nlp_report import corpus_stats, write_report
from app.nlp.preprocess import TextPreprocessor

SONGS = [
    {"title": "Numb", "artist": "Linkin Park", "lyrics": "I'm tired of being what you want me to be, feeling numb",
     "language": "en", "genre": "rock"},
    {"title": "Corazón", "artist": "Maná", "lyrics": "Mi corazón está roto, roto, roto de amor", "language": "es",
     "genre": "rock"},
    {"title": "Levels", "artist": "Avicii", "lyrics": "Oh sometimes I get a good feeling, feeling", "language": "en",
     "genre": "electronic"},
]


def test_corpus_stats_counts_tokens_and_vocabulary_at_each_stage():
    stats = corpus_stats(SONGS, TextPreprocessor())

    stages = stats["stages"]
    assert list(stages) == ["tokens", "sin_stopwords", "stemming", "documento"]
    assert stages["documento"]["total"] >= stages["stemming"]["total"]  # el título se conserva completo
    assert stages["tokens"]["total"] > stages["sin_stopwords"]["total"] == stages["stemming"]["total"]
    assert stages["sin_stopwords"]["vocab"] >= stages["stemming"]["vocab"]  # feeling/feel, roto/rot se agrupan
    assert stats["documents"] == 3
    assert stats["empty_documents"] == 0
    assert stats["top_terms_by_genre"]["rock"][0][0] == "es:rot"
    assert dict(stats["top_terms_by_genre"]["electronic"])["en:feel"] == 2


def test_write_report_saves_json_and_charts(tmp_path):
    files = write_report(SONGS, TextPreprocessor(), tmp_path)

    names = {f.name for f in files}
    assert names == {"nlp-stats.json", "nlp-vocabulario-por-etapa.png", "nlp-top-terminos-por-genero.png"}
    assert json.loads((tmp_path / "nlp-stats.json").read_text())["documents"] == 3
