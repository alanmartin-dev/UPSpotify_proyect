# Pipeline — Fase 00: Esqueleto

> La F0 no procesa datos de canciones: prepara dónde se van a guardar y cómo se genera la evidencia. Bitácora: [README.md](README.md)

## Vista general
![pipeline-general](img/pipeline-general.svg)

<sub>Fuente editable: [`img/pipeline-general.mmd`](img/pipeline-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


## Pasos

### 1. Contenedores
- **Archivo:** `docker-compose.yml`.
- `postgres` (imagen `pgvector/pgvector:pg16`, puerto host 5434) con volumen `pgdata` para los datos.
- `search-service` (Python 3.12) monta `backend/` en `/workspace`, así que todo lo que genera (CSV, capturas, modelos) aparece en tu carpeta, a tu nombre (UID 1000).

### 2. Bases de datos
- `upspotify`: datos reales.
- `upspotify_test`: la crea `db/init/01-test-db.sql` la primera vez que arranca el volumen. Los tests de integración **solo** usan esta (`TEST_DATABASE_URL`), porque borran y recrean tablas.

### 3. Esquema
- **Implementado en:** `app/infra/db.py` → `init_db()` (idempotente) y `app/infra/orm.py` (clases).
- Entrada: nada. Salida: extensión `vector` + 4 tablas. Diagrama ER en `docs/INFRA.md §4`.

### 4. Evidencia
- `app/tools/env_info.py` → `collect_env()`: CPU, núcleos, RAM, SO, kernel, Python, versiones de librerías → JSON.
- `app/tools/capture.py` → `render_png()`: salida de consola con colores → SVG (rich) → PNG (cairosvg).

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? | Cómo se regenera |
|---|---|---|---|
| Datos de Postgres | volumen Docker `pgdata` | ❌ | `docker compose up -d postgres` + `app.cli init-db` |
| Specs de la PC | `docs/fases/<fase>/evidencia/env.json` | ❌ (docs local) | `app.cli env --out …` |
| Capturas | `docs/fases/<fase>/img/*.png` | ❌ (docs local) | `app.cli capture --out … -- <cmd>` |

## Comandos
```bash
docker compose up -d postgres
docker compose run --rm search-service python -m app.cli init-db
docker compose run --rm search-service python -m app.cli env
docker compose run --rm search-service python -m app.cli capture --out /workspace/x.png -- pytest -q
```
