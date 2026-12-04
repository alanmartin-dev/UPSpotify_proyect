# Fase 06 — API HTTP (FastAPI)

> Flujo de datos de la fase (con "corazon partio" de la petición a la respuesta): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-04 · Rama: `feature/api` · Commit: ver `git log` de la rama

## 1. Qué se hizo
- **Objetivo:** exponer la búsqueda (F4), las recomendaciones (F5) y el filtro de género (F5b) por HTTP, con la forma exacta que espera el front.
- **Requisitos del PDF que cubre:** **R2** y **R3** llegan a la interfaz: top 10 por coseno, 3 recomendaciones por canción y el fragmento de letra (`snippet`) en la respuesta.
- **Contrato:** [`docs/api-contract.md`](../../../../docs/api-contract.md) + [`frontend/src/services/types.ts`](../../../../frontend/src/services/types.ts) + nuestra propuesta [`docs/contract-proposal.md`](../../contract-proposal.md) (§1 snippet, §4 noMatch, §5 género, §6 salud y errores, §7 escala de `score`).

| Archivo | Para qué |
|---|---|
| `app/api/main.py` | `create_app(service, search_log, cors_origins)`: rutas, validación, CORS, registro. `create_default_app()`: composición con `models/` y Postgres |
| `app/api/contract.py` | `SearchResult` → JSON de `types.ts` (`Track`, `RankedTrack`, `SearchResponse`) |
| `app/domain/models.py`, `app/domain/ports.py` | `SearchLogEntry` y puerto `SearchLog` |
| `app/infra/search_log.py` | `PostgresSearchLog`: una fila de `search_log` por búsqueda |
| `app/services/search_service.py` | `search(..., related_k)` para respetar `relatedK` |
| `docker-compose.yml` | servicio `api` (uvicorn, healthcheck, `API_HOST_PORT`, `CORS_ORIGINS`) |
| `requirements.in/.txt` | `fastapi 0.165.1`, `uvicorn 0.55.0` (congelado con `pip freeze` en python:3.12-slim) |
| `.claude/skills/verify-backend/` (local) | skill de verificación: launch, doctor, drive, evidencia, cleanup + feature map |

**Rutas**

| Ruta | Qué hace |
|---|---|
| `GET /api/health` | `{"status":"ok","songs":2100,"model":"tfidf-cosine · título α=0.9","genres":["electronic","hiphop","rock"]}` |
| `GET /api/search?q=&topK=10&relatedK=3[&genre=]` | búsqueda; `q` 1–500, `topK` 1–50, `relatedK` 0–10; `genre=all` = sin filtro |
| `POST /api/search` | igual, con `{"query","topK","relatedK","genre"}` |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| `create_app(service, search_log, cors)` con dependencias inyectadas | app global que lee la BD al importarse | los tests usan el **pipeline real en memoria** sin Postgres; la composición vive en un solo lugar (`create_default_app`) |
| JSON armado a mano en `contract.py` | `response_model` de Pydantic con `exclude_none` | `previewUrl` debe estar **siempre** (null si no hay audio) y los demás opcionales **ausentes**, no null: `exclude_none` borraría `previewUrl` |
| `Track.id` = id de la BD como string | ids tipo `"track-36"` | `types.ts` pide string; el número es estable y es el que guarda `search_log.top_ids` |
| Género desconocido → 422 con los válidos | ignorarlo, o 400 | mismo código que el resto de errores de validación de FastAPI; el mensaje sirve para el selector del front |
| Sin coincidencias → 200 con `noMatch` | 404 | no es un error del cliente (propuesta §4) |
| Si `search_log` falla, se registra el error y la búsqueda responde | propagar el error | el registro es auditoría; no puede tumbar la búsqueda (probado con un log que siempre falla) |
| CORS solo para `CORS_ORIGINS` (por defecto `http://localhost:5173`) | `*` | el contrato lo permite en desarrollo, pero un origen explícito es lo seguro por defecto |
| Índices cargados una vez al arrancar; `launch` recrea el contenedor | recargar en cada consulta | ≈ 25 ms por búsqueda; tras `app.cli index` hay que reiniciar `api` |
| Puerto del host configurable (`API_HOST_PORT`) | 8000 fijo | en esta máquina el 8000 lo usa otro proyecto (`.env` local: 8010) |

## 3. Diagrama
![pipeline](img/pipeline.svg)

<sub>Fuente editable: [`img/pipeline.mmd`](img/pipeline.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

## 4. Cómo se probó
**Tests (TDD): rojo → verde.** Rojo inicial: `ModuleNotFoundError: No module named 'app.api'` ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)); `test_search_log.py` falló con `ImportError: SearchLogEntry` antes de implementarlo. Verde: **217/217** ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)) + **6/6 sobre el corpus real** ([`evidencia/pytest-corpus.txt`](evidencia/pytest-corpus.txt)).

| Test | Qué garantiza |
|---|---|
| `test_api.py` (17) | forma exacta de `types.ts` (claves de `Track`, tipos, opcionales ausentes, `previewUrl` siempre); `score` ∈ (0, 1] y descendente; `related` con una entrada por resultado, fuera del top y sin repetir; GET = POST; `topK`/`relatedK` respetados; `noMatch` + `message`; filtro y 422 de género; 5 parámetros inválidos → 422; cada búsqueda registrada; un log que falla no rompe; CORS solo para el front; `/api/health` |
| `test_search_log.py` (1, integración) | una fila por búsqueda en Postgres con `query_clean` = términos, `origin`, latencia, `top_ids` |
| `test_search_service.py` (+1) | `related_k` por búsqueda |

**Incidencias (registradas con honestidad):**
- `test_defaults_are_ten_results_and_three_related` estaba mal planteado: con 18 canciones de prueba, 10 en el top dejan 8 para recomendar sin repetir. Se corrigió para exigir el 1.º grupo completo y ninguno > 3.
- El test de `related_k` en `test_search_service.py` se escribió junto con la implementación: su rojo no está confirmado.
- `StarletteDeprecationWarning` (httpx vs httpx2 en `TestClient`): solo afecta a los tests; no se agregó la dependencia.
- La skill `verify-backend` tenía un bug: dos búsquedas en el mismo segundo compartían archivo de evidencia. Se detectó al probarla y se corrigió (sufijo en milisegundos).

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | 42 (muestra de 300 canciones para el blast radius) |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16`; API en el servicio `api` (uvicorn 0.55.0) |
| Repeticiones (N) | 20 por ruta tras 1 de calentamiento, por HTTP desde el host |
| Comando | `.claude/skills/verify-backend/scripts/verify-backend.sh launch` |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | fastapi 0.165.1 · uvicorn 0.55.0 · pydantic 2.14.4 · numpy 2.5.5 · scipy 1.18.1 |

**Tiempos por HTTP** ([`evidencia/timings.csv`](evidencia/timings.csv), N = 20)
| Operación | Media | Desv. |
|---|---|---|
| `GET /api/health` | 4,05 ms | 0,40 |
| `GET /api/search` "corazon partio" (10 + 30 recomendaciones) | 30,32 ms | 1,20 |
| `GET /api/search` "musica ligera" | 29,03 ms | 0,39 |
| `GET /api/search` "musica ligera" `genre=rock` | 21,48 ms | 0,64 |
| `GET /api/search` sin coincidencias | 4,68 ms | 0,45 |

Respecto de la búsqueda por CLI (24,5 ms, F5b), HTTP + JSON + `search_log` suman ≈ 5 ms.

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| TDD rojo | ![](img/00-pytest-rojo.png) |
| TDD verde 217/217 | ![](img/01-pytest-verde.png) |
| `pytest -m corpus` 6/6 | ![](img/02-pytest-corpus.png) |
| `GET /api/health` | ![](img/03-health.png) |
| `GET /api/search` (JSON completo de 1 resultado) | ![](img/04-search-get.png) |
| `POST /api/search` "Only You" | ![](img/05-search-post.png) |
| Sin coincidencias, género inválido y parámetros inválidos | ![](img/06-nomatch-y-errores.png) |
| CORS | ![](img/07-cors.png) |
| Filas de `search_log` | ![](img/08-search-log.png) |
| Blast radius (1820 búsquedas HTTP) | ![](img/09-blast-radius.png) |
| Tiempos | ![](img/10-tiempos.png) |

## 6. Cómo probarlo tú
Desde `backend/`:
```bash
# 1. Levantar todo (Postgres + datos + índices + API)
.claude/skills/verify-backend/scripts/verify-backend.sh launch
# → "listo en http://localhost:8010"   (o el puerto de API_HOST_PORT en tu .env)
#    sin la skill: docker compose up -d api   (con los índices ya construidos)

# 2. Salud
curl -s localhost:8010/api/health
# → {"status":"ok","songs":2100,"model":"tfidf-cosine · título α=0.9","genres":["electronic","hiphop","rock"]}

# 3. Buscar
curl -s "localhost:8010/api/search?q=corazon%20partio&topK=3&relatedK=3"
# → results[0].track.title = "Corazones Rojos", con snippet y 3 en related["1710"]

# 4. Filtro y errores
curl -s "localhost:8010/api/search?q=rock&genre=pop"
# → 422 · "género desconocido 'pop'; válidos: electronic, hiphop, rock"
curl -s "localhost:8010/api/search?q=xyzqerty"
# → results [] · meta.noMatch true · "No se encontraron canciones relacionadas"

# 5. Documentación interactiva de FastAPI
# abre http://localhost:8010/docs

# 6. Tests
docker compose run --rm search-service pytest -q
# → "217 passed"

# 7. Apagar lo que levantó la skill
.claude/skills/verify-backend/scripts/verify-backend.sh cleanup
```

## 7. Blast radius y pendientes
- **Hecho del que depende que esto sea seguro:** que el **JSON real** respete el contrato del front con **cualquier** consulta. **Probado ejecutándolo** por HTTP contra el contenedor `api`: 900 consultas del corpus (seed 42: títulos, título + artista y versos) + 10 casos límite (`"   "`, `"@@@"`, `"123"`, emojis, tildes, 500 caracteres…), por GET y por POST = **1820/1820 cumplen el contrato** ([`evidencia/blast-radius.txt`](evidencia/blast-radius.txt)). 17 504 grupos de `related`, todos con 3. 10 respuestas `noMatch` correctas. Parámetros inválidos → 422.
- **Qué podría romper:**
  - Tras `app.cli index` la API sigue con los índices viejos hasta reiniciarse (`docker compose restart api`, o `verify-backend.sh launch`).
  - `backend/docs/` está en `.gitignore`: la propuesta de contrato hay que **compartirla a mano** con el dueño del front.
  - El front todavía usa `MockMusicRepository`. Hasta que exista `HttpMusicRepository` (fuera de `backend/`), la prueba "front real con `VITE_API_BASE_URL`" del plan queda pendiente.
- **Pendientes:**
  - Que el front implemente `HttpMusicRepository` y muestre `snippet`, `noMatch/message` y el selector de género (propuesta §5–§8).
  - F7: `POST /api/search/audio` con `origin = voice` sobre este mismo `create_app`.
