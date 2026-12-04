# Pipeline — Fase 06: API HTTP

> Cómo viaja una búsqueda desde el front hasta el JSON de respuesta y la fila de `search_log`. Bitácora (pruebas, tiempos, capturas): [README.md](README.md)

## Vista general
![pipeline](img/pipeline.svg)

<sub>Fuente editable: [`img/pipeline.mmd`](img/pipeline.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

**Ejemplo que se sigue en todo el documento:** `GET /api/search?q=corazon%20partio&topK=1&relatedK=3` ([`evidencia/search-get.txt`](evidencia/search-get.txt)).

## Pasos

### 0. Arranque (una vez)
- **Qué hace:** arma el servicio con los índices ya construidos y abre la conexión a Postgres.
- **Implementado en:** [`app/api/main.py`](../../../search-service/app/api/main.py) → `create_default_app()` (uvicorn `--factory`)
- **Entrada:** `models/tfidf.*`, `models/tfidf_title.*` (F3–F5b), tabla `songs`, variables `DATABASE_URL`, `MODELS_DIR`, `CORS_ORIGINS`.
- **Salida:** `create_app(service, PostgresSearchLog(engine), cors_origins)`. Los índices quedan en memoria; si se reconstruyen con `app.cli index`, hay que reiniciar `api`.

### 1. Validación de la petición
- **Qué hace:** FastAPI valida los parámetros antes de tocar el modelo.
- **Implementado en:** `main.py` → `SearchRequest` (POST) y los `Query(...)` de `GET /api/search`
- **Reglas:** `q`/`query` de 1 a 500 caracteres · `topK` de 1 a 50 (por defecto 10) · `relatedK` de 0 a 10 (por defecto 3) · `genre` opcional.
- **Ejemplo real:** `topK=51` → `422`; `q` ausente → `422`.
- **CORS:** solo los orígenes de `CORS_ORIGINS` (`http://localhost:5173`) reciben `Access-Control-Allow-Origin`; métodos GET/POST, cabecera `Content-Type`.

### 2. Búsqueda y recomendaciones (sin cambios respecto de F5b)
- **Implementado en:** [`app/services/search_service.py`](../../../search-service/app/services/search_service.py) → `SearchService.search(query, k=topK, genre=genre, related_k=relatedK)`
- `score = 0,9 · coseno(canción) + 0,1 · coseno(título)`; con `genre`, las canciones de otro género no compiten. Recomendaciones: mismo género primero, fuera del top, sin repetir, ordenadas por coseno.
- Nuevo en F6: `related_k` por búsqueda (antes fijo en 3). `relatedK=0` no llama al recomendador.
- Género desconocido → `ValueError` → la API responde **422** con los géneros válidos.
- **Ejemplo real:**
  ```
  "corazon partio" → top 1: Corazones Rojos — Los Prisioneros (0,0723)
                     related: La Llorona (0,0468) · Labios Rotos (0,0442) · Come, Come, Come (0,0440)
  ```

### 3. Traducción al contrato del front
- **Qué hace:** convierte `SearchResult` al JSON de `src/services/types.ts`.
- **Implementado en:** [`app/api/contract.py`](../../../search-service/app/api/contract.py) → `search_response()`, `track()`
- **Reglas:**
  - `Track.id` = id de la BD como string; `genres = [genre]`; `durationMs` = 0 si falta.
  - `previewUrl` **siempre** presente (`null` si no hay audio); `album`, `coverUrl`, `year`, `externalUrl` **ausentes** si no hay dato.
  - `related` tiene una clave por cada resultado (aunque su lista esté vacía).
  - `meta = {model, tookMs, candidates}`; sin coincidencias se agregan `noMatch: true` y `message`.
- **Ejemplo real** (recortado):
  ```json
  {"query": "corazon partio",
   "results": [{"track": {"id": "1710", "title": "Corazones Rojos", "artist": "Los Prisioneros",
                          "previewUrl": "https://audio-ssl.itunes.apple.com/…m4a", "durationMs": 212547,
                          "genres": ["rock"], "album": "Colección Suprema", "coverUrl": "https://is1-ssl.mzstatic.com/…",
                          "year": 1990, "externalUrl": "https://music.apple.com/…"},
                "score": 0.0723,
                "snippet": "Corazones rojos\nCorazones fuertes\nEspaldas débiles de mujer"}],
   "related": {"1710": [{"track": {"id": "1483", "title": "La Llorona", …}, "score": 0.0468}, …]},
   "meta": {"model": "tfidf-cosine · título α=0.9", "tookMs": …, "candidates": 2100}}
  ```

### 4. Registro en `search_log`
- **Qué hace:** guarda la consulta, los términos, el modelo, el origen, la latencia y los ids del top.
- **Implementado en:** `main.py` → `SearchLogEntry(origin="text")` → [`app/infra/search_log.py`](../../../search-service/app/infra/search_log.py) → `PostgresSearchLog.record()`
- **Regla:** si el registro falla, se escribe el error en el log del servidor y la respuesta sale igual.
- **Ejemplo real** ([`evidencia/search-log.txt`](evidencia/search-log.txt)):
  ```
  1909 | corazon partio | text | tfidf-cosine · título α=0.9 | 12.2 ms | {1710}
  1911 | xyzqerty       | text | tfidf-cosine · título α=0.9 |  2.3 ms | {}
  ```

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? | Cómo se regenera |
|---|---|---|---|
| Índices que carga la API | `search-service/models/` | no | `python -m app.cli index` + reiniciar `api` |
| Respuesta JSON | solo en la respuesta HTTP | — | — |
| Registro de búsquedas | tabla `search_log` (Postgres) | no | se llena con cada búsqueda |
| Evidencia de la fase | `docs/fases/fase-06-api/evidencia/` | no (`docs/` ignorado) | `verify-backend.sh search/post/log` |

## Comandos
```bash
# Levantar la API (Postgres + índices ya construidos)
docker compose up -d api                       # http://localhost:${API_HOST_PORT:-8000}
# o todo desde cero, con la skill
.claude/skills/verify-backend/scripts/verify-backend.sh launch

# Consultar
curl -s "localhost:8010/api/search?q=corazon%20partio&topK=1&relatedK=3"
curl -s -X POST localhost:8010/api/search -H 'Content-Type: application/json' -d '{"query":"Only You","topK":3}'

# Ver el registro
docker compose exec postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select id, query, origin, latency_ms, top_ids from search_log order by id desc limit 5"
```
