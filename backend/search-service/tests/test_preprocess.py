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
    ("canciones de amor", "es", ["es:cancion", "es:amor"]),
    ("Corazón partío", "es", ["es:corazon", "es:parti"]),
    ("feeling so faithless expecting", "en", ["en:feel", "en:faithless", "en:expect"]),
    ("99 Problems", "en", ["en:99", "en:problem"]),
])
def test_document_is_stemmed_with_the_song_language(text, lang, expected):
    assert pp.document(text, lang, bigrams=False) == expected


def test_query_without_accents_or_enie_matches_the_document():
    doc = set(pp.document("El niño del corazón", "es"))
    assert doc <= set(pp.query("el nino del corazon"))


def test_query_is_stemmed_with_both_languages():
    q = pp.query("corazones feeling")
    assert "es:corazon" in q  # stemmer español
    assert "en:feel" in q  # stemmer inglés


@pytest.mark.parametrize("text,lang", [
    ("I'm tired of being what you want me to be, feeling so faithless", "en"),
    ("Vivo por amarte y no me canso de soñar contigo cada noche", "es"),
])
def test_every_document_term_is_reachable_from_a_query_with_the_same_words(text, lang):
    assert set(pp.document(text, lang)) <= set(pp.query(text))


def test_query_keeps_repeated_terms_for_term_frequency():
    assert pp.query("love love").count("en:love") == 2


def test_lyrics_made_only_of_stopwords_give_no_terms():
    assert pp.document("the and of", "en") == []


def test_document_text_joins_title_artist_and_lyrics():
    assert document_text("Numb", "LINKIN PARK", "I'm tired") == "Numb\nLINKIN PARK\nI'm tired"


def test_steps_show_every_stage_of_the_pipeline():
    steps = pp.steps("[Chorus] Corazón ROTO de amor", "es")
    assert list(steps) == ["original", "normalizado", "tokens", "sin_stopwords", "stemming", "terminos"]
    assert steps["tokens"] == ["corazon", "roto", "de", "amor"]
    assert steps["sin_stopwords"] == ["corazon", "roto", "amor"]
    assert steps["stemming"] == ["corazon", "rot", "amor"]
    assert steps["terminos"] == ["es:corazon", "es:rot", "es:amor", "es:corazon_rot", "es:rot_amor"]


@pytest.mark.parametrize("title,artist,lang", [
    ("Only You", "Yazoo", "en"), ("I'll Be There", "Mariah Carey", "en"), ("Tú", "Maná", "es"),
    ("Sintiendo", "Canserbero", "es"), ("Nada", "Zoé", "es"), ("7", "Akapellah", "es"),
])
def test_titles_made_only_of_stopwords_are_still_findable_by_title(title, artist, lang):
    doc = pp.song_document(title, artist, "letra cualquiera con amor y dolor", lang)
    assert set(pp.query(title)) & set(doc)


def test_song_document_keeps_every_title_word_but_filters_lyrics():
    doc = pp.song_document("Only You", "Yazoo", "Only you and me", "en")
    assert doc[:3] == ["en:onli", "en:you", "en:onli_you"]  # título completo (stemmed) + bigrama
    assert doc[3:] == ["en:yazoo"]                          # artista + letra sin stopwords


def test_query_falls_back_to_unfiltered_words_only_when_everything_is_a_stopword():
    assert "en:you" in pp.query("only you")    # todo stopwords → se usan sus palabras
    q = pp.query("only love")                  # hay contenido → no hay fallback
    assert "en:love" in q and "en:onli" not in q and "es:only" not in q


# --- Prefijo de idioma (idea de Alan): un stem español y uno inglés iguales NO son el mismo término ---

def test_document_terms_carry_the_song_language():
    assert pp.document("corazón roto", "es", bigrams=False) == ["es:corazon", "es:rot"]
    assert pp.document("party", "en", bigrams=False) == ["en:parti"]


def test_spanish_partio_and_english_party_no_longer_collide():
    # Snowball("partio") == Porter("party") == "parti": sin prefijo, "corazon partio" traía fiestas en inglés.
    query = set(pp.query("corazon partio"))
    assert "en:parti" not in query
    assert not query & set(pp.document("We're gonna throw a party", "en"))
    assert "es:parti" in query and "es:parti" in pp.document("Corazón partío", "es")


def test_query_terms_are_prefixed_with_each_language_stemmer():
    q = pp.query("corazones feeling", bigrams=False)
    assert {"es:corazon", "en:feel"} <= set(q)


# --- Bigramas dentro de la misma línea (idea de Alan / Katsuro) ---

def test_bigrams_join_adjacent_content_words_of_the_same_line():
    assert pp.document("música ligera", "es") == ["es:music", "es:liger", "es:music_liger"]


def test_bigrams_never_cross_a_line_break():
    doc = pp.document("música\nligera", "es")
    assert "es:music_liger" not in doc and {"es:music", "es:liger"} <= set(doc)


def test_query_bigram_matches_the_document_bigram():
    assert "es:music_liger" in pp.query("Musica Ligera")


def test_bigrams_can_be_switched_off_to_measure_them():
    plain = TextPreprocessor(bigrams=False)
    assert plain.document("música ligera", "es") == ["es:music", "es:liger"]
    assert not any("_" in t for t in plain.query("musica ligera"))




def test_a_verse_in_the_other_language_keeps_the_song_language():
    # Medido: detectar el idioma por línea empeoraba la búsqueda de versos bilingües (idf, ver docstring).
    doc = pp.document("I want you in my life tonight", "es", bigrams=False)
    assert doc[0] == "es:want" and set(doc) & set(pp.query("I want you in my life tonight"))
