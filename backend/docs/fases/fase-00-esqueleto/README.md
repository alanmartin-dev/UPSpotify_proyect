# Fase 00 — Esqueleto

> Flujo de datos de la fase: [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-03 · Rama: `backend` · Commit: `d90f6b7`

## 1. Qué se hizo
- **Objetivo:** base ejecutable y reproducible sobre la que se construyen F1–F9: contenedores, base de datos con las 4 clases, tests y herramientas de evidencia.
- **Requisito del PDF que cubre:** ninguno directamente; habilita R1–R4, B5, B6 y la entrega de "fichero(s) de Python con el modelo" y diagramas.
- **Cambios** (todo en `backend/`):

| Archivo | Para qué |
|---|---|
| `docker-compose.yml` | `postgres` (pgvector/pgvector:pg16, puerto host **5434**) + `search-service` (Python 3.12) montando `backend/` en `/workspace` |
| `db/init/01-test-db.sql` | crea `upspotify_test`, base **separada** para tests |
| `.env.example` → `.env` | credenciales locales, `DATABASE_URL`, `TEST_DATABASE_URL` |
| `search-service/Dockerfile` | `python:3.12-slim` + `libcairo2` y fuente DejaVu (para capturas PNG) |
| `search-service/requirements.in` / `requirements.txt` | dependencias directas / **congeladas con versión exacta** (`pip freeze`) |
| `app/infra/orm.py` | clases `Song`, `SongEmbedding`, `SearchLog`, `ExperimentRun` (SQLAlchemy 2 + pgvector) |
| `app/infra/db.py` | `make_engine()`, `init_db()` idempotente (`CREATE EXTENSION vector` + tablas) |
| `app/tools/env_info.py` | specs de la PC + versiones → JSON |
| `app/tools/capture.py` | salida de consola (ANSI) → PNG |
| `app/cli.py` | `env`, `capture`, `init-db` |
| `tests/` | 7 tests (2 unitarios, 5 de integración con Postgres) |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Todo corre en Docker con Python 3.12 | Python 3.14 local | 3.14 es muy nuevo: torch / faster-whisper pueden no tener wheels; Docker da el mismo entorno en cualquier PC |
| Base `upspotify_test` separada | mismos tests sobre `upspotify` | los tests de integración hacen `DROP TABLE`; nunca deben tocar datos reales (probado en §7) |
| Puerto host 5434 | 5433 | 5433 ya está ocupado en esta PC |
| `SongEmbedding.embedding` = `vector` sin dimensión fija | `vector(1024)` | permite guardar varios modelos para comparar; la búsqueda es exacta (sin HNSW), que no necesita dimensión fija |
| `create_all` sin Alembic | migraciones Alembic | esquema pequeño y estable para un proyecto académico; `init_db` es idempotente |
| Contenedor corre como UID 1000 | root | los archivos generados (capturas, CSV, modelos) quedan a nombre del usuario |
| `requirements.txt` congelado | versiones libres | reproducibilidad exacta de experimentos |

## 3. Diagrama
![arquitectura-contenedores](img/arquitectura-contenedores.svg)

<sub>Fuente editable: [`img/arquitectura-contenedores.mmd`](img/arquitectura-contenedores.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


Clases de la BD: ver diagrama ER en `docs/INFRA.md §4`.

## 4. Cómo se probó

**Tests (TDD): rojo → verde**
| Test | Falló antes por | Pasa después |
|---|---|---|
| `test_capture::test_render_png_writes_an_image_with_the_console_text` | `ModuleNotFoundError: app.tools.capture` | ✅ |
| `test_env_info::test_collect_env_reports_machine_specs_and_versions` | `ModuleNotFoundError: app.tools.env_info` | ✅ |
| `test_orm::test_init_db_creates_the_four_tables_and_pgvector` | `ModuleNotFoundError: app.infra.db` | ✅ |
| `test_orm::test_init_db_is_idempotent` | ídem | ✅ |
| `test_orm::test_song_is_unique_per_source_and_external_id` | ídem | ✅ |
| `test_orm::test_embeddings_are_searchable_by_cosine_distance` | ídem | ✅ |
| `test_orm::test_search_log_and_experiment_run_store_arrays_and_json` | ídem | ✅ |

Salidas: [`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt) · [`evidencia/03-pytest-verde.txt`](evidencia/03-pytest-verde.txt)

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | `42` (vectores aleatorios del test de pgvector, `numpy.random.default_rng(42)`) |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16` |
| Docker | Docker 29.1.3 · Compose v5.7.0 |
| Repeticiones (N) | 5, tras 1 de calentamiento |
| Comando de tiempos | script en `evidencia/timings.txt` (ver §6 paso 5) |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO del contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 (trixie) | 7.0.0-43-generic | 3.12.16 | SQLAlchemy 2.1.9 · psycopg 3.3.9 · pgvector 0.5.1 · numpy 2.5.5 |

**Tiempos** ([`evidencia/timings.csv`](evidencia/timings.csv))
| Operación | Media (ms) | Desv. (ms) | Mín | Máx | N |
|---|---|---|---|---|---|
| `init_db` (esquema ya existente) | 1.08 | 0.06 | 1.01 | 1.16 | 5 |
| suite `pytest` completa (7 tests) | 1500.22 | 7.79 | 1493.59 | 1513.14 | 5 |

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| Specs de la PC (`app.cli env`) | ![](img/01-env.png) |
| TDD rojo: módulos inexistentes | ![](img/02-pytest-rojo.png) |
| TDD verde: 7/7 | ![](img/03-pytest-verde.png) |
| `init-db` | ![](img/04-init-db.png) |
| Esquema en Postgres (`\dt`, `\d songs`, extensión vector) | ![](img/05-esquema-postgres.png) |
| Docker en el host | ![](img/06-docker.png) |
| Tiempos N=5 | ![](img/07-tiempos.png) |
| Blast radius | ![](img/08-blast-radius.png) |

## 6. Cómo probarlo tú
Desde `backend/`:
```bash
# 1. Preparar variables (solo la primera vez)
cp -n .env.example .env
# → no imprime nada; existe backend/.env

# 2. Construir imagen y levantar Postgres
docker compose build search-service && docker compose up -d postgres
# → "Image upspotify-search:dev Built" y "Container backend-postgres-1 Started"

# 3. Tests
docker compose run --rm search-service pytest -v
# → "7 passed"

# 4. Crear el esquema en la BD real y verlo
docker compose run --rm search-service python -m app.cli init-db
docker compose exec postgres psql -U upspotify -d upspotify -c '\dt'
# → "Esquema listo: ..." y 4 tablas: experiment_runs, search_log, song_embeddings, songs

# 5. Specs de tu PC
docker compose run --rm search-service python -m app.cli env
# → JSON con cpu, ram_gb, os, python 3.12.x, packages

# 6. Captura de cualquier comando a PNG
docker compose run --rm search-service python -m app.cli capture --out /workspace/prueba.png -- pytest -q
# → crea backend/prueba.png con la salida de pytest (bórralo después)
```
Si el paso 2 falla con `address already in use`, cambia `POSTGRES_HOST_PORT` en `.env`.

## 7. Blast radius y pendientes
- **Hecho del que depende que esto sea seguro:** los tests de integración hacen `DROP TABLE`, pero solo sobre `upspotify_test`, nunca sobre `upspotify`. **Probado ejecutándolo:** se insertó una canción centinela en la BD real, se corrió la suite completa y la centinela seguía ahí (`count = 1`); luego se borró. → [`evidencia/blast-radius.txt`](evidencia/blast-radius.txt), ![](img/08-blast-radius.png)
- **Qué podría romper:**
  - `db/init/01-test-db.sql` solo se ejecuta al crear el volumen por primera vez; si se borra `upspotify_test` a mano, hay que recrear el volumen (`docker compose down -v`, **borra los datos**) o crearla con `CREATE DATABASE`.
  - `vector` sin dimensión no admite índice HNSW/IVFFlat; si algún día se necesita, se crea un índice por modelo con cast a dimensión fija.
- **Pendientes:**
  - `git_commit` sale `null` dentro del contenedor (solo se monta `backend/`, no el `.git` de la raíz); se rellenará desde el host al registrar experimentos.
  - Commit de F0: `d90f6b7` (sin push).
