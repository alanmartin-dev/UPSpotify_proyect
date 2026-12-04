"""Smoke test de la API (opcional: requiere httpx2, que viene con sentence-transformers)."""
import os
import unittest
from pathlib import Path

os.environ.setdefault("UPS_EMBEDDER", "lsa")

from app.engine import Engine, load_songs  # noqa: E402

try:
    from fastapi.testclient import TestClient
    from app.api import app, state  # noqa: E402
except Exception:  # httpx2 no instalado
    TestClient = None
    app = state = None

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "data" / "sample" / "songs.csv"


@unittest.skipIf(TestClient is None, "httpx2 no instalado")
class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SAMPLE.exists():
            raise unittest.SkipTest("Falta data/sample/songs.csv")
        state["engine"] = Engine.build(load_songs(SAMPLE), source=SAMPLE)
        cls.client = TestClient(app)

    def test_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertGreater(r.json()["songs"], 0)

    def test_search(self):
        r = self.client.post("/api/search", json={"query": "música ligera", "mode": "hybrid", "k": 3})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["results"])
        self.assertEqual(len(body["results"]), 3)

    def test_song_and_genres(self):
        self.assertEqual(self.client.get("/api/songs/0").status_code, 200)
        self.assertEqual(self.client.get("/api/songs/999999").status_code, 404)
        self.assertEqual(self.client.get("/api/genres").status_code, 200)


if __name__ == "__main__":
    unittest.main()
