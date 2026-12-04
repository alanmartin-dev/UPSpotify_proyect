from app.nlp.preprocess import TextPreprocessor
from app.retrieval.snippet import SnippetExtractor

snip = SnippetExtractor(TextPreprocessor())
pp = TextPreprocessor()

LYRICS = """Primera línea sin nada
Segunda línea tranquila

Tercera línea del mar
Mi corazón está roto
y no sé qué hacer
Sexta línea final
Séptima línea"""


def test_snippet_centers_on_the_line_with_the_query_terms():
    text = snip.extract(LYRICS, "es", pp.query("corazon roto"))
    lines = text.split("\n")
    assert lines[0] == "Mi corazón está roto"
    assert 2 <= len(lines) <= 4


def test_snippet_matches_ignoring_accents_and_case():
    assert "Mi corazón está roto" in snip.extract(LYRICS, "es", pp.query("CORAZON"))


def test_snippet_prefers_the_line_with_more_distinct_query_terms():
    lyrics = "el mar azul\nla noche y el mar\nla noche del mar azul\notra cosa\nfin"
    first = snip.extract(lyrics, "es", pp.query("noche mar azul")).split("\n")[0]
    assert first == "la noche del mar azul"


def test_snippet_falls_back_to_the_first_lines_when_nothing_matches():
    text = snip.extract(LYRICS, "es", pp.query("guitarra"))
    assert text.split("\n") == ["Primera línea sin nada", "Segunda línea tranquila", "Tercera línea del mar"]


def test_snippet_near_the_end_still_has_at_least_two_lines():
    lines = snip.extract(LYRICS, "es", pp.query("séptima")).split("\n")
    assert lines[-1] == "Séptima línea" and len(lines) >= 2


def test_snippet_of_short_lyrics_returns_what_exists():
    assert snip.extract("una sola línea", "es", pp.query("sola")) == "una sola línea"
