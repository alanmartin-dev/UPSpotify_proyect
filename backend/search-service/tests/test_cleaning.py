import pytest

from app.domain.models import TrackMeta
from app.ingest.cleaning import (
    balanced_sample,
    dedupe,
    genre_family,
    is_variant,
    matches_artist,
    normalize_title,
    usable_lyrics,
)


def _t(ext, title, artist="Linkin Park", genre="Hard Rock", year=2003):
    return TrackMeta(external_id=ext, title=title, artist=artist, album="A", source_genre=genre,
                     year=year, duration_ms=200000, cover_url=None, preview_url="p", external_url=None)


@pytest.mark.parametrize("itunes_genre,family", [
    ("Rock", "rock"), ("Hard Rock", "rock"), ("Alternative", "rock"), ("Metal", "rock"), ("Rock y Alternativo", "rock"),
    ("Electronic", "electronic"), ("Dance", "electronic"), ("House", "electronic"), ("Techno", "electronic"),
    ("Hip-Hop/Rap", "hiphop"), ("Rap", "hiphop"), ("Hip-Hop", "hiphop"), ("Urbano latino", "hiphop"),
    ("Soundtrack", None), ("Pop", None), (None, None),
])
def test_genre_family_groups_itunes_subgenres(itunes_genre, family):
    assert genre_family(itunes_genre) == family


@pytest.mark.parametrize("title", [
    "What I've Done (Live)", "Papercut (Live at Milton Keynes)", "Bleed It Out (NerF 2012 Remix)",
    "Pts.Of.Athrty (The Crystal Method Remix)", "Numb (Acoustic Version)", "In the End (Demo)",
    "Faint (Instrumental)", "Crawling - Radio Edit", "Numb (Karaoke)", "Step Up (Live) [Bonus Track]",
    "Feel So Close (Nero Dub)", "Forever Yours (Tim’s 2016 Ibiza Version)", "Danza Rota (Me Verás Volver Gira 2007)",
    "Levels (VIP)", "Song (Extended)", "Persiana Americana (Unplugged)", "Song (Versión Acústica)",
    "Who I Am (Acapella)", "Song (A Capella)",
])
def test_is_variant_detects_non_original_versions(title):
    assert is_variant(title)


@pytest.mark.parametrize("title", [
    "Numb", "Good Goodbye (feat. Pusha T & Stormzy)", "My December (Bonus Track)", "Liver", "Remember the Name",
    "Numb (Album Version)", "Paint It Black (Remastered 2011)", "Crawling (Single Version)", "Touring Song",
])
def test_is_variant_keeps_originals(title):
    assert not is_variant(title)


def test_normalize_title_ignores_parentheses_brackets_and_case():
    assert normalize_title("Good Goodbye (feat. Pusha T) [Bonus Track]") == normalize_title("GOOD GOODBYE")


@pytest.mark.parametrize("artist,ok", [
    ("LINKIN PARK", True), ("JAŸ-Z & LINKIN PARK", True), ("Busta Rhymes", False), ("Mistah Nerf", False),
])
def test_matches_artist_rejects_other_artists(artist, ok):
    assert matches_artist(artist, "Linkin Park") is ok


def test_dedupe_keeps_earliest_release_per_artist_and_title():
    tracks = [_t("2", "Numb (Bonus Track)", year=2010), _t("1", "Numb", year=2003), _t("3", "Faint")]
    kept = dedupe(tracks)
    assert [t.external_id for t in kept] == ["1", "3"]


def test_dedupe_ignores_how_itunes_spells_the_collaboration():
    tracks = [_t("1414300769", "Darkside (feat. Au/Ra & Tomine Harket)", artist="Alan Walker", year=2018),
              _t("1445141160", "Darkside", artist="Alan Walker, Au/Ra & Tomine Harket", year=2018)]
    assert [t.external_id for t in dedupe(tracks)] == ["1414300769"]


def test_usable_lyrics_rejects_missing_short_and_instrumental():
    long_text = "word " * 60
    assert usable_lyrics(long_text, instrumental=False, min_words=50)
    assert not usable_lyrics(None, instrumental=False, min_words=50)
    assert not usable_lyrics("too short", instrumental=False, min_words=50)
    assert not usable_lyrics(long_text, instrumental=True, min_words=50)


def test_balanced_sample_is_reproducible_with_seed_and_balanced():
    pools = {"rock": list(range(100)), "electronic": list(range(100, 150)), "hiphop": list(range(150, 400))}
    a = balanced_sample(pools, per_genre=60, seed=42)
    b = balanced_sample(pools, per_genre=60, seed=42)
    assert a == b
    assert len(a["rock"]) == 60 and len(a["hiphop"]) == 60
    assert len(a["electronic"]) == 50  # no hay suficientes: se toman todas
    assert balanced_sample(pools, per_genre=60, seed=7) != a
