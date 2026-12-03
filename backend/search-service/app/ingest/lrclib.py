"""Fuente de letras: LRCLIB (sin clave). Se usa plainLyrics."""

from app.domain.models import Lyrics, TrackMeta
from app.ingest.http_cache import CachedHttp


class LrclibSource:
    URL = "https://lrclib.net/api/get"

    def __init__(self, http: CachedHttp):
        self.http = http

    def lyrics_for(self, track: TrackMeta) -> Lyrics | None:
        params = {"artist_name": track.artist, "track_name": track.title}
        if track.album:
            params["album_name"] = track.album
        if track.duration_ms:
            params["duration"] = round(track.duration_ms / 1000)
        body = self.http.get_json(self.URL, params)
        if not body:
            return None
        return Lyrics(text=body.get("plainLyrics"), instrumental=bool(body.get("instrumental")))
