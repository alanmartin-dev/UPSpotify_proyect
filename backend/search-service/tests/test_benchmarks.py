"""Benchmarks externos (F9): JamendoLyrics (es/en) y MSD (musiXmatch + Last.fm).

Se prueban con archivos mínimos con el MISMO formato que los reales (ver docs del experimento).
"""

import json
import zipfile

import numpy as np
import pytest

from app.benchmarks.datasets import load_jamendo, load_lastfm_similars, load_msd, load_upspotify_csv
from app.benchmarks.metrics import random_precision_at_k, rank_of, same_artist_baseline, songs_by_artist, summarize_ranks, title_group
from app.benchmarks.pipeline import build_search_service
from app.benchmarks.queries import bag_queries, short_verse, verse_lines
from app.domain.models import SongRecord
from app.nlp.preprocess import TextPreprocessor


def _song(i, title, lyrics, artist="A", genre="Rock", language="en"):
    return SongRecord(id=i, title=title, artist=artist, album=None, genre=genre, year=None, duration_ms=None,
                      cover_url=None, preview_url=None, external_url=f"ext-{i}", lyrics=lyrics, language=language)


# ---------- datasets ----------

def _jamendo_row(title, language, text, genre="Pop", artist="X"):
    return {"name": title.replace(" ", "_"), "url": f"https://jamendo/{title}", "artist": artist, "title": title,
            "genre": genre, "license_type": "BY", "language": language, "lyric_overlap": False,
            "polyphonic": False, "non_lexical": False, "text": text, "lines": "[]", "words": "[]",
            "file_name": "x.mp3"}


def test_load_jamendo_keeps_only_requested_languages_with_offset_ids(tmp_path):
    path = tmp_path / "metadata.jsonl"
    rows = [_jamendo_row("Baila", "es", "baila baila\nhasta que me enamores"),
            _jamendo_row("Lied", "de", "ich bin"),
            _jamendo_row("Give Me", "en", "lay awake at night", genre="Hip-Hop")]
    path.write_text("\n".join(json.dumps(r) for r in rows))
    songs = load_jamendo(path, languages=("es", "en"), id_offset=1_000_000)
    assert [(s.id, s.title, s.language, s.genre) for s in songs] == [
        (1_000_000, "Baila", "es", "Pop"), (1_000_001, "Give Me", "en", "Hip-Hop")]
    assert songs[0].lyrics == "baila baila\nhasta que me enamores"
    assert songs[0].external_url == "https://jamendo/Baila"


def _mxm_zip(path):
    content = ("# comment\n%i,the,love,heart,babi,night\n"
               "TR1,111,1:5,3:2,4:1\n"
               "TR2,222,2:3,5:4,6:1\n"
               "TR3,333,3:1\n")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mxm_dataset_test.txt", content)


def _matches_zip(path):
    content = ("# comment\n"
               "TR1<SEP>Msd Artist<SEP>Msd Title<SEP>111<SEP>Ana<SEP>Love Song\n"
               "TR2<SEP>B<SEP>Night<SEP>222<SEP>Beto<SEP>Night Babe\n"
               "TR9<SEP>Z<SEP>Z<SEP>999<SEP>Zed<SEP>Not In Test\n")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mxm_779k_matches.txt", content)


def test_load_msd_expands_bag_of_words_and_joins_titles(tmp_path):
    _mxm_zip(tmp_path / "mxm.zip")
    _matches_zip(tmp_path / "matches.zip")
    songs, tids = load_msd(tmp_path / "mxm.zip", tmp_path / "matches.zip")
    # TR3 no tiene título en el archivo de matches → se descarta (no se puede buscar por título)
    assert [tids[s.id] for s in songs] == ["TR1", "TR2"]
    first = songs[0]
    assert (first.title, first.artist, first.language) == ("Love Song", "Ana", "en")
    words = first.lyrics.split()
    assert words.count("i") == 5 and words.count("love") == 2 and words.count("heart") == 1 and len(words) == 8
    assert sorted(songs[1].lyrics.split()) == sorted(["the"] * 3 + ["babi"] * 4 + ["night"])


def test_load_lastfm_similars_keeps_only_targets_in_the_corpus(tmp_path):
    with zipfile.ZipFile(tmp_path / "lastfm.zip", "w") as z:
        z.writestr("lastfm_test/", "")
        z.writestr("lastfm_test/A/B/C/TR1.json", json.dumps(
            {"artist": "a", "similars": [["TR2", 0.9], ["TR77", 0.8], ["TR3", 0.2]], "tags": []}))
        z.writestr("lastfm_test/A/B/C/TR5.json", json.dumps({"similars": [["TR1", 1.0]]}))
        z.writestr("lastfm_test/A/B/C/TR2.json", json.dumps({"similars": []}))
    sims = load_lastfm_similars(tmp_path / "lastfm.zip", keep={"TR1", "TR2", "TR3"}, min_score=0.0)
    assert sims == {"TR1": [("TR2", 0.9), ("TR3", 0.2)]}
    assert load_lastfm_similars(tmp_path / "lastfm.zip", keep={"TR1", "TR2", "TR3"}, min_score=0.5) == {
        "TR1": [("TR2", 0.9)]}


def test_load_upspotify_csv_numbers_rows_from_one(tmp_path):
    path = tmp_path / "c.csv"
    path.write_text("title,artist,album,genre,year,duration_ms,cover_url,preview_url,external_url,lyrics,language\n"
                    "Hola,Ana,,rock,2000,1,,,,la letra,es\n"
                    "Hi,Bob,,hiphop,,2,,,,the words,en\n")
    songs = load_upspotify_csv(path)
    assert [(s.id, s.title, s.genre, s.language, s.year) for s in songs] == [
        (1, "Hola", "rock", "es", 2000), (2, "Hi", "hiphop", "en", None)]


# ---------- consultas ----------

LYRICS = "uno\nlay awake at night wondering how\nlay awake at night wondering how\nshort line\nthrough all the pain i took the blame"


def test_verse_lines_are_distinct_lines_with_enough_words():
    assert verse_lines(LYRICS, min_words=6) == ["lay awake at night wondering how",
                                                 "through all the pain i took the blame"]


def test_short_verse_is_consecutive_words_and_reproducible():
    line = "through all the pain i took the blame"
    a = short_verse(line, n_words=4, seed="42:7")
    assert a == short_verse(line, n_words=4, seed="42:7")
    assert len(a.split()) == 4 and a in line


def test_bag_queries_sample_content_words_reproducibly():
    pp = TextPreprocessor()
    bag = "the the the love love heart night night night night"
    q = bag_queries(bag, pp, n_words=3, seed="42:1")
    assert q == bag_queries(bag, pp, n_words=3, seed="42:1")
    assert len(q.split()) == 3 and "the" not in q.split()
    assert set(q.split()) <= {"love", "heart", "night"}


# ---------- métricas ----------

def test_rank_of_respects_ties_by_id_and_zero_score_means_not_found():
    ids = np.array([5, 3, 9, 1])
    scores = np.array([0.5, 0.5, 0.9, 0.0])
    assert rank_of(scores, ids, 9) == 1
    assert rank_of(scores, ids, 3) == 2      # empate con 5: gana el id menor
    assert rank_of(scores, ids, 5) == 3
    assert rank_of(scores, ids, 1) is None   # score 0: la búsqueda nunca la devolvería


def test_summarize_ranks_counts_not_found_as_miss():
    s = summarize_ranks([1, 2, 11, None])
    assert s["n"] == 4
    assert s["recall@1"] == pytest.approx(0.25)
    assert s["recall@10"] == pytest.approx(0.5)
    assert s["mrr"] == pytest.approx((1 + 0.5 + 1 / 11 + 0) / 4)
    assert s["no_encontrada"] == pytest.approx(0.25)


def test_random_precision_is_relevant_over_candidates():
    # una canción con 4 similares entre 101 canciones: 100 candidatas (sin ella misma)
    assert random_precision_at_k(n_relevant=4, n_candidates=100) == pytest.approx(0.04)


def test_title_group_separates_unique_from_repeated_titles():
    songs = [_song(1, "Intro", ""), _song(2, "INTRO!", ""), _song(3, "Numb", "")]
    group = title_group(songs)
    assert (group[1], group[2], group[3]) == ("título repetido", "título repetido", "título único")


def test_same_artist_baseline_picks_up_to_k_other_songs_of_the_artist():
    songs = [_song(1, "a", "", artist="X"), _song(2, "b", "", artist="X"), _song(3, "c", "", artist="X"),
             _song(4, "d", "", artist="X"), _song(5, "e", "", artist="Y")]
    import random
    by_artist = songs_by_artist(songs)
    picks = same_artist_baseline(songs[0], by_artist, k=3, rng=random.Random(1))
    assert len(picks) == 3 and set(picks) == {2, 3, 4}
    assert same_artist_baseline(songs[4], by_artist, k=3, rng=random.Random(1)) == []


# ---------- pipeline en memoria ----------

def test_build_search_service_uses_the_project_pipeline_end_to_end():
    songs = [_song(1, "Corazón Roto", "mi corazón está roto\nno sé qué hacer", language="es"),
             _song(2, "Night Drive", "we drive all night long\nunder the city lights"),
             _song(3, "Sol", "el sol de la mañana\nme despierta", language="es")]
    service = build_search_service(songs, TextPreprocessor())
    result = service.search("corazon roto")
    assert result.results[0].song.id == 1
    assert result.results[0].snippet.startswith("mi corazón está roto")
    assert service.search("xyzqwerty").no_match
    assert set(service.recommender.recommend([2], k=3)) == {2}
