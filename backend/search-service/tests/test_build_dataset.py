import csv

from app.domain.models import Lyrics, TrackMeta
from app.ingest.build_dataset import CSV_COLUMNS, DatasetConfig, build_dataset

LYRICS_EN = ("I'm tired of being what you want me to be feeling so faithless lost under the surface "
             "don't know what you're expecting of me put under the pressure of walking in your shoes ") * 3
LYRICS_ES = ("vivo por amarte y no me canso de soñar contigo cada noche bajo la luna llena "
             "mi corazón te espera siempre aunque la vida nos separe de nuevo mañana ") * 3


def _track(ext, title, artist, genre, preview_url="p"):
    return TrackMeta(external_id=ext, title=title, artist=artist, album="A", source_genre=genre, year=2000,
                     duration_ms=200000, cover_url="c", preview_url=preview_url, external_url="e")


class FakeMusic:
    CATALOG = {
        "Rocker": [_track("1", "Song A", "Rocker", "Rock"), _track("2", "Song A (Live)", "Rocker", "Rock"),
                   _track("3", "Song B", "Rocker", "Pop"), _track("4", "Song C", "Rocker", "Hard Rock")],
        "DJ": [_track("5", "Track D", "DJ", "Dance"), _track("6", "Track E", "DJ", "Electronic")],
        "MC": [_track("7", "Rap F", "MC", "Hip-Hop/Rap"), _track("8", "Rap G", "MC", "Hip-Hop/Rap"),
               _track("9", "Rap H", "MC", "Hip-Hop/Rap", preview_url=None)],
    }

    def tracks_by_artist(self, artist):
        return self.CATALOG[artist]


class FakeLyrics:
    def lyrics_for(self, track):
        if track.external_id == "6":
            return None
        if track.external_id == "8":
            return Lyrics(text="corta", instrumental=False)
        return Lyrics(text=LYRICS_ES if track.external_id == "7" else LYRICS_EN, instrumental=False)


def _config(tmp_path):
    return DatasetConfig(seed=42, per_genre=10, max_per_artist=10, min_words=30,
                         artists={"rock": ["Rocker"], "electronic": ["DJ"], "hiphop": ["MC"]},
                         out_csv=tmp_path / "canciones.csv", out_stats=tmp_path / "stats.json")


def test_build_dataset_writes_clean_balanced_csv_with_contract_columns(tmp_path):
    stats = build_dataset(_config(tmp_path), FakeMusic(), FakeLyrics())

    rows = list(csv.DictReader((tmp_path / "canciones.csv").open()))
    assert list(rows[0].keys()) == CSV_COLUMNS
    ids = {r["external_id"]: r for r in rows}
    assert set(ids) == {"1", "4", "5", "7"}  # 2 live, 3 pop, 6 sin letra, 8 letra corta
    assert ids["1"]["genre"] == "rock" and ids["5"]["genre"] == "electronic" and ids["7"]["genre"] == "hiphop"
    assert ids["7"]["language"] == "es" and ids["1"]["language"] == "en"
    assert ids["1"]["lyrics_source"] == "lrclib" and ids["1"]["source"] == "itunes"
    assert ids["1"]["seed_artist"] == "Rocker"

    assert stats["songs_total"] == 4
    assert stats["by_seed_artist"] == {"Rocker": 2, "DJ": 1, "MC": 1}
    assert stats["by_genre"] == {"electronic": 1, "hiphop": 1, "rock": 2}
    assert stats["dropped"] == {"variant": 1, "genre_mismatch": 1, "no_preview": 1, "no_lyrics": 1, "short_lyrics": 1}


def test_build_dataset_is_reproducible(tmp_path):
    build_dataset(_config(tmp_path), FakeMusic(), FakeLyrics())
    first = (tmp_path / "canciones.csv").read_bytes()
    build_dataset(_config(tmp_path), FakeMusic(), FakeLyrics())
    assert (tmp_path / "canciones.csv").read_bytes() == first


import pytest

from app.ingest.build_dataset import detect_language


@pytest.mark.parametrize("text,lang", [
    ("Steam machine\nSteam machine\nSteam machine\nSteam machine", "en"),
    ("Set me free\nSet me free\nSet me free\nSet me free\nSet me free", "en"),
    ("Love, Love, Make Love\nLove, Love, Make Love\nLove, Love, Make Love", "en"),
    ("You can feel\nYou can feel\nOh, oh, oh\nYou can feel\nYou can feel", "en"),
    ("Cae el sol, y en la ciudad se apagan las luces de la noche que me lleva", "es"),
    ("I'm tired of being what you want me to be, feeling so faithless", "en"),
])
def test_detect_language_chooses_between_spanish_and_english(text, lang):
    assert detect_language(text) == lang


def test_detect_language_never_returns_other_languages():
    assert detect_language("Musique\nMusique\nMusique\nMusique") in {"en", "es"}


class CollabMusic:
    """Dos artistas semilla con la misma colaboración publicada con trackId distinto (caso real: Martin Garrix & David Guetta)."""

    def tracks_by_artist(self, artist):
        collab = "Martin Garrix & David Guetta"
        ext = {"Martin Garrix": "100", "David Guetta": "200"}[artist]
        return [_track(ext, "So Far Away (feat. Jamie Scott)", collab, "Dance"),
                _track(ext + "1", f"Solo de {artist}", artist, "Dance")]


def test_the_same_song_reached_from_two_seed_artists_is_kept_once(tmp_path):
    cfg = DatasetConfig(seed=42, per_genre=10, max_per_artist=10, min_words=30,
                        artists={"electronic": ["Martin Garrix", "David Guetta"]},
                        out_csv=tmp_path / "c.csv", out_stats=tmp_path / "s.json")

    stats = build_dataset(cfg, CollabMusic(), FakeLyrics())

    titles = [r["title"] for r in csv.DictReader((tmp_path / "c.csv").open())]
    assert titles.count("So Far Away (feat. Jamie Scott)") == 1
    assert len(titles) == 3
    assert stats["dropped"]["duplicate_other_seed"] == 1
