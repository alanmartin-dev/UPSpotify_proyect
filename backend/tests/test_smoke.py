"""Smoke tests sin dependencias extra:  python -m unittest discover -s tests -v"""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("UPS_EMBEDDER", "lsa")
os.environ.setdefault("UPS_NGRAM", "1")
os.environ.setdefault("UPS_INTENT", "1")

from app.engine import Engine, load_songs  # noqa: E402
from app.ingest import clean_title  # noqa: E402
from app.intent import detect_intent  # noqa: E402
from app.nlp import doc_terms, normalize_title, query_terms  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "data" / "sample" / "songs.csv"


class NLPTests(unittest.TestCase):
    def test_query_terms_stem_and_bigram(self):
        terms = query_terms("música ligera")
        self.assertIn("es:music", terms)
        self.assertIn("es:liger", terms)
        self.assertTrue(any("|" in t for t in terms))

    def test_line_language_mixed_lyrics(self):
        terms = doc_terms("I want a girl like me\nEsa latina está rica", "es")
        self.assertTrue(any(t.startswith("en:") for t in terms))
        self.assertTrue(any(t.startswith("es:") for t in terms))

    def test_ingest_clean_title(self):
        self.assertEqual(clean_title("De Música Ligera Remasterizado 2007"), "De Música Ligera")
        self.assertEqual(clean_title("Get Lucky (feat. Pharrell Williams)"), "Get Lucky")
        self.assertEqual(clean_title("Soy Yo (Sing 2 Mix)"), "Soy Yo")

    def test_intent(self):
        intent = detect_intent("música ligera")
        self.assertIn("pop", intent.genres)
        self.assertIn("rock", detect_intent("rock").genres)
        self.assertIn("reggaeton", detect_intent("reggaeton").genres)


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SAMPLE.exists():
            raise unittest.SkipTest("Falta data/sample/songs.csv; ejecuta python make_sample.py")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.index = Path(cls.tmp.name) / "index.joblib"
        cls.engine = Engine.build(load_songs(SAMPLE), source=SAMPLE)
        cls.engine.save(cls.index)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_sample_build(self):
        self.assertGreater(len(self.engine.songs), 0)
        self.assertGreater(self.engine.M.shape[0], 0)

    def test_hybrid_search(self):
        res = self.engine.search("música ligera", "hybrid")
        self.assertTrue(res["results"])
        self.assertTrue(res["intent"]["name"])
        self.assertIsNotNone(res["took_ms"])

    def test_intent_filter_rock(self):
        res = self.engine.search("rock", "hybrid")
        self.assertTrue(res["results"])
        self.assertTrue(all(r["genre"] == "rock" for r in res["results"]),
                        [(r["title"], r["genre"]) for r in res["results"]])

    def test_recommendations_exclude_top_and_have_snippet(self):
        res = self.engine.search("guitarra fuego", "hybrid")
        top = {r["id"] for r in res["results"]}
        for r in res["results"]:
            self.assertLessEqual(len(r["recommendations"]), 3)
            self.assertTrue(r["snippet"])
            for rec in r["recommendations"]:
                self.assertNotIn(rec["id"], top)
                self.assertTrue(rec["snippet"])

    def test_tfidf_returns_only_matches(self):
        res = self.engine.search("zzzz inexistente", "tfidf")
        self.assertEqual(res["results"], [])
        self.assertTrue(res["notice"])

    def test_load_index(self):
        eng = Engine.load(self.index)
        self.assertEqual(len(eng.songs), len(self.engine.songs))
        self.assertTrue(eng.search("amor", "hybrid")["results"])


if __name__ == "__main__":
    unittest.main()
