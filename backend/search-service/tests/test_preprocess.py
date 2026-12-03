import pytest

from app.nlp.preprocess import TextPreprocessor, document_text, normalize

pp = TextPreprocessor()


def test_normalize_lowercases_and_removes_section_tags_accents_and_punctuation():
    assert normalize("[Chorus]\nCorazón, ¡ROTO! [Verse 1: Eminem] Niño") == "corazon roto nino"


def test_normalize_keeps_digits():
    assert normalize("99 Problems (feat. Jay-Z)") == "99 problems feat jay z"


def test_tokenize_removes_spanish_and_english_stopwords_and_single_letters():
    assert pp.tokenize("I'm tired of being what you want me to be") == ["tired", "want"]
    assert pp.tokenize("Y tú no sabes lo que es el amor") == ["sabes", "amor"]


def test_stopwords_are_removed_with_or_without_accents():
    assert pp.tokenize("más mas tú tu está esta") == []


@pytest.mark.parametrize("text,lang,expected", [
    ("canciones de amor", "es", ["cancion", "amor"]),
    ("Corazón partío", "es", ["corazon", "parti"]),
    ("feeling so faithless expecting", "en", ["feel", "faithless", "expect"]),
    ("99 Problems", "en", ["99", "problem"]),
])
def test_document_is_stemmed_with_the_song_language(text, lang, expected):
    assert pp.document(text, lang) == expected


def test_query_without_accents_or_enie_matches_the_document():
    doc = set(pp.document("El niño del corazón", "es"))
    assert doc <= set(pp.query("el nino del corazon"))


def test_query_is_stemmed_with_both_languages():
    q = pp.query("corazones feeling")
    assert "corazon" in q  # stemmer español
    assert "feel" in q  # stemmer inglés


@pytest.mark.parametrize("text,lang", [
    ("I'm tired of being what you want me to be, feeling so faithless", "en"),
    ("Vivo por amarte y no me canso de soñar contigo cada noche", "es"),
])
def test_every_document_term_is_reachable_from_a_query_with_the_same_words(text, lang):
    assert set(pp.document(text, lang)) <= set(pp.query(text))


def test_query_keeps_repeated_terms_for_term_frequency():
    assert pp.query("love love").count("love") == 2


def test_lyrics_made_only_of_stopwords_give_no_terms():
    assert pp.document("the and of", "en") == []


def test_document_text_joins_title_artist_and_lyrics():
    assert document_text("Numb", "LINKIN PARK", "I'm tired") == "Numb\nLINKIN PARK\nI'm tired"


def test_steps_show_every_stage_of_the_pipeline():
    steps = pp.steps("[Chorus] Corazón ROTO de amor", "es")
    assert list(steps) == ["original", "normalizado", "tokens", "sin_stopwords", "stemming"]
    assert steps["tokens"] == ["corazon", "roto", "de", "amor"]
    assert steps["sin_stopwords"] == ["corazon", "roto", "amor"]
    assert steps["stemming"] == ["corazon", "rot", "amor"]


@pytest.mark.parametrize("title,artist,lang", [
    ("Only You", "Yazoo", "en"), ("I'll Be There", "Mariah Carey", "en"), ("Tú", "Maná", "es"),
    ("Sintiendo", "Canserbero", "es"), ("Nada", "Zoé", "es"), ("7", "Akapellah", "es"),
])
def test_titles_made_only_of_stopwords_are_still_findable_by_title(title, artist, lang):
    doc = pp.song_document(title, artist, "letra cualquiera con amor y dolor", lang)
    assert set(pp.query(title)) & set(doc)


def test_song_document_keeps_every_title_word_but_filters_lyrics():
    doc = pp.song_document("Only You", "Yazoo", "Only you and me", "en")
    assert doc[:2] == ["onli", "you"]          # título completo (stemmed)
    assert doc[2:] == ["yazoo"]                # artista + letra sin stopwords


def test_query_falls_back_to_unfiltered_words_only_when_everything_is_a_stopword():
    assert "you" in pp.query("only you")       # todo stopwords → se usan sus palabras
    q = pp.query("only love")                  # hay contenido → no hay fallback
    assert "love" in q and "onli" not in q and "only" not in q
