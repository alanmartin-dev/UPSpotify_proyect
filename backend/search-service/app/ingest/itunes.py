"""Fuente musical: iTunes Search API (sin clave). Metadatos, carátula y preview de 30 s."""

from app.domain.models import TrackMeta
from app.ingest.cleaning import matches_artist
from app.ingest.http_cache import CachedHttp


def has_previews(body: dict) -> bool:
    """Una respuesta con canciones pero sin NINGÚN previewUrl es degradada.

    Caso real (2026-12-03): `term=Paramore&limit=200` devolvía 0/199 previews de forma
    consistente, mientras que `term=paramore` (misma búsqueda, otra URL) devolvía 193/193:
    la CDN de Apple sirve una respuesta vieja para esa URL exacta.
    """
    songs = [r for r in body.get("results", []) if r.get("kind") == "song"]
    return not songs or any(r.get("previewUrl") for r in songs)


class ItunesSource:
    URL = "https://itunes.apple.com/search"

    def __init__(self, http: CachedHttp, country: str = "US"):
        self.http = http
        self.country = country

    def tracks_by_artist(self, artist: str) -> list[TrackMeta]:
        body: dict = {}
        # La búsqueda no distingue mayúsculas: el término en minúsculas es una URL equivalente
        # que solo se pide si la original llega degradada.
        for term in dict.fromkeys([artist, artist.lower()]):
            params = {"term": term, "entity": "song", "attribute": "artistTerm", "limit": 200, "country": self.country}
            body = self.http.get_json(self.URL, params, valid=has_previews) or {}
            if has_previews(body):
                break
        return [
            self._to_track(r)
            for r in body.get("results", [])
            if r.get("kind") == "song" and matches_artist(r.get("artistName", ""), artist)
        ]

    @staticmethod
    def _to_track(r: dict) -> TrackMeta:
        release = r.get("releaseDate") or ""
        artwork = r.get("artworkUrl100")
        return TrackMeta(
            external_id=str(r["trackId"]),
            title=r["trackName"],
            artist=r["artistName"],
            album=r.get("collectionName"),
            source_genre=r.get("primaryGenreName"),
            year=int(release[:4]) if release[:4].isdigit() else None,
            duration_ms=r.get("trackTimeMillis"),
            cover_url=artwork.replace("100x100bb", "600x600bb") if artwork else None,
            preview_url=r.get("previewUrl"),
            external_url=r.get("trackViewUrl"),
        )
