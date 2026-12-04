import json
from pathlib import Path

from app.domain.models import TrackMeta
from app.ingest.http_cache import CachedHttp, NotFound
from app.ingest.itunes import ItunesSource
from app.ingest.lrclib import LrclibSource

FIX = Path(__file__).parent / "fixtures"


class FakeTransport:
    """Simula la red: responde según la URL y cuenta las llamadas."""

    def __init__(self, routes: dict[str, object]):
        self.routes, self.calls = routes, []

    def __call__(self, url: str, params: dict) -> object:
        self.calls.append((url, params))
        body = self.routes.get(url)
        if body is None:
            raise NotFound(url)
        return body


def test_cached_http_hits_network_once_per_request_and_persists_to_disk(tmp_path):
    transport = FakeTransport({"https://x/api": {"ok": 1}})
    http = CachedHttp(tmp_path, "src", transport, min_interval_s=0)

    assert http.get_json("https://x/api", {"q": "a"}) == {"ok": 1}
    assert http.get_json("https://x/api", {"q": "a"}) == {"ok": 1}
    assert len(transport.calls) == 1

    fresh = CachedHttp(tmp_path, "src", FakeTransport({}), min_interval_s=0)
    assert fresh.get_json("https://x/api", {"q": "a"}) == {"ok": 1}  # sale del disco, sin red


def test_cached_http_caches_not_found_too(tmp_path):
    transport = FakeTransport({})
    http = CachedHttp(tmp_path, "src", transport, min_interval_s=0)
    assert http.get_json("https://x/missing", {}) is None
    assert http.get_json("https://x/missing", {}) is None
    assert len(transport.calls) == 1


def test_itunes_source_parses_songs_of_the_requested_artist_only(tmp_path):
    body = json.loads((FIX / "itunes_linkin_park.json").read_text())
    http = CachedHttp(tmp_path, "itunes", FakeTransport({ItunesSource.URL: body}), min_interval_s=0)

    tracks = ItunesSource(http).tracks_by_artist("Linkin Park")

    titles = {t.title for t in tracks}
    assert "Numb" in titles and "Crawling (Live)" in titles
    assert all("Busta" not in t.artist for t in tracks)
    numb = next(t for t in tracks if t.title == "Numb")
    assert numb.external_id == "528437514"
    assert numb.year == 2003 and numb.duration_ms == 187508 and numb.source_genre == "Hard Rock"
    assert numb.preview_url.endswith(".m4a")
    assert numb.cover_url.endswith("600x600bb.jpg")


def _numb() -> TrackMeta:
    return TrackMeta(external_id="528437514", title="Numb", artist="LINKIN PARK", album="Meteora",
                     source_genre="Hard Rock", year=2003, duration_ms=187508, cover_url=None,
                     preview_url=None, external_url=None)


def test_lrclib_source_returns_plain_lyrics(tmp_path):
    body = json.loads((FIX / "lrclib_numb.json").read_text())
    http = CachedHttp(tmp_path, "lrclib", FakeTransport({LrclibSource.URL: body}), min_interval_s=0)

    lyrics = LrclibSource(http).lyrics_for(_numb())

    assert lyrics.text.startswith("I'm tired of being what you want me to be")
    assert lyrics.instrumental is False


def test_lrclib_source_returns_none_when_not_found(tmp_path):
    http = CachedHttp(tmp_path, "lrclib", FakeTransport({}), min_interval_s=0)
    assert LrclibSource(http).lyrics_for(_numb()) is None


class SequenceTransport:
    """Devuelve una respuesta distinta en cada llamada."""

    def __init__(self, bodies):
        self.bodies, self.calls = list(bodies), 0

    def __call__(self, url, params):
        self.calls += 1
        return self.bodies.pop(0)


def test_cached_http_does_not_persist_invalid_responses_and_refreshes_them(tmp_path):
    degraded, good = {"ok": False}, {"ok": True}
    is_valid = lambda body: body["ok"]

    first = CachedHttp(tmp_path, "src", SequenceTransport([degraded]), min_interval_s=0)
    assert first.get_json("https://x", {}, valid=is_valid) == degraded  # se usa, pero no se guarda

    second = CachedHttp(tmp_path, "src", SequenceTransport([good]), min_interval_s=0)
    assert second.get_json("https://x", {}, valid=is_valid) == good
    assert second.network_calls == 1

    third = CachedHttp(tmp_path, "src", SequenceTransport([]), min_interval_s=0)
    assert third.get_json("https://x", {}, valid=is_valid) == good  # ya guardada: sin red


def test_itunes_refetches_a_cached_response_where_no_song_has_a_preview(tmp_path):
    body = json.loads((FIX / "itunes_linkin_park.json").read_text())
    degraded = {**body, "results": [{**r, "previewUrl": None} for r in body["results"]]}
    stale = CachedHttp(tmp_path, "itunes", SequenceTransport([degraded]), min_interval_s=0)
    stale._path(ItunesSource.URL, {}).parent.mkdir(parents=True, exist_ok=True)
    params = {"term": "Linkin Park", "entity": "song", "attribute": "artistTerm", "limit": 200, "country": "US"}
    stale._path(ItunesSource.URL, params).write_text(json.dumps({"url": ItunesSource.URL, "params": params, "body": degraded}))

    fresh = CachedHttp(tmp_path, "itunes", SequenceTransport([body]), min_interval_s=0)
    tracks = ItunesSource(fresh).tracks_by_artist("Linkin Park")

    assert fresh.network_calls == 1
    assert all(t.preview_url for t in tracks)


class ParamsTransport:
    """Respuesta según el `term` pedido (simula la CDN de Apple sirviendo una URL degradada)."""

    def __init__(self, by_term):
        self.by_term, self.terms = by_term, []

    def __call__(self, url, params):
        self.terms.append(params["term"])
        return self.by_term[params["term"]]


def test_itunes_retries_with_an_equivalent_url_when_the_response_is_degraded(tmp_path):
    body = json.loads((FIX / "itunes_linkin_park.json").read_text())
    degraded = {**body, "results": [{**r, "previewUrl": None} for r in body["results"]]}
    transport = ParamsTransport({"Linkin Park": degraded, "linkin park": body})
    http = CachedHttp(tmp_path, "itunes", transport, min_interval_s=0)

    tracks = ItunesSource(http).tracks_by_artist("Linkin Park")

    assert transport.terms == ["Linkin Park", "linkin park"]
    assert tracks and all(t.preview_url for t in tracks)


def test_itunes_does_not_retry_healthy_responses(tmp_path):
    body = json.loads((FIX / "itunes_linkin_park.json").read_text())
    transport = ParamsTransport({"Linkin Park": body})
    ItunesSource(CachedHttp(tmp_path, "itunes", transport, min_interval_s=0)).tracks_by_artist("Linkin Park")
    assert transport.terms == ["Linkin Park"]
