"""GET JSON con caché en disco (data/raw/<fuente>/) y pausa mínima entre llamadas.

Idempotente: una petición ya respondida (incluido un 404) nunca vuelve a la red,
salvo que su respuesta no pase la validación `valid` (respuesta degradada de la API):
esas no se guardan y, si ya estaban en caché, se vuelven a pedir.
"""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path

import httpx

Transport = Callable[[str, dict], object]


class NotFound(Exception):
    pass


def httpx_transport(timeout_s: float = 20.0, retries: int = 4) -> Transport:
    client = httpx.Client(timeout=timeout_s, headers={"User-Agent": "UPSpotify-academic/0.1"}, follow_redirects=True)

    def get(url: str, params: dict) -> object:
        for attempt in range(retries):
            try:
                resp = client.get(url, params=params)
            except httpx.TransportError:
                if attempt == retries - 1:
                    raise
                time.sleep(2**attempt)
                continue
            if resp.status_code == 404:
                raise NotFound(url)
            if resp.status_code in (403, 429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(5 * 2**attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError(f"sin respuesta de {url}")

    return get


class CachedHttp:
    def __init__(self, cache_dir: Path, source: str, transport: Transport, min_interval_s: float):
        self.dir = Path(cache_dir) / source
        self.dir.mkdir(parents=True, exist_ok=True)
        self.transport = transport
        self.min_interval_s = min_interval_s
        self._last_call = 0.0
        self.network_calls = 0

    def _path(self, url: str, params: dict) -> Path:
        key = json.dumps([url, sorted(params.items())], ensure_ascii=False)
        return self.dir / f"{hashlib.sha256(key.encode()).hexdigest()[:24]}.json"

    def get_json(self, url: str, params: dict, valid: Callable[[object], bool] | None = None) -> object | None:
        path = self._path(url, params)
        if path.exists():
            cached = json.loads(path.read_text())["body"]
            if cached is None or valid is None or valid(cached):
                return cached

        wait = self.min_interval_s - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()
        self.network_calls += 1
        try:
            body = self.transport(url, params)
        except NotFound:
            body = None
        if body is None or valid is None or valid(body):
            path.write_text(json.dumps({"url": url, "params": params, "body": body}, ensure_ascii=False))
        return body
