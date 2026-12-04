# UPSpotify — Arquitectura e infraestructura del backend

Derivada de la arquitectura de **Jobia** (`Istinger/Chatbot-IA-Project`): un microservicio Python responsable de todo el ML, PostgreSQL + pgvector y Docker. Se simplifica a lo que pide el proyecto:

| Jobia | UPSpotify | Motivo |
|---|---|---|
| `api` Node + Express (auth, Prisma, chat) | **eliminado** | Aquí solo reenviaría `/api/search`; FastAPI sirve `/api/*` directo |
| `matching` (FastAPI + fastembed + pgvector) | `search-service` | Añade TF-IDF propio (requisito), Qwen3 embeddings (bono) y Whisper (bono) |
| `worker` (BullMQ cada 6 h) | `indexer` (job a demanda, CLI) | Corpus estático: no hace falta cola |
| `postgres` (`pgvector/pgvector:pg16`) | igual | |
| `redis` | **fuera por ahora** | La caché distorsiona las mediciones de tiempo; se añade si hace falta |
| Nginx Proxy Manager / VPS | **diferido** | Primero se prueban todas las fases en local |
| re-vectorización idempotente (`embedding IS NULL`) | igual, vía `content_hash` | |

---

## 1. Vista general (local)

![infra-vista-general](img/infra-vista-general.svg)

<sub>Fuente editable: [`img/infra-vista-general.mmd`](img/infra-vista-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


## 2. Flujo de una búsqueda

![infra-flujo-busqueda](img/infra-flujo-busqueda.svg)

<sub>Fuente editable: [`img/infra-flujo-busqueda.mmd`](img/infra-flujo-busqueda.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


**Voz (bono):** `POST /api/search/audio` (multipart `file`) → faster-whisper → texto → mismo `SearchService` con `origin=voice`.

## 3. Capas (SOLID)

```
api/ (HTTP, FastAPI)  →  services/SearchService  →  domain/ports.py (Protocols)
                                                        ▲
         nlp/ · retrieval/ (tfidf, embed, recommender, snippet) · ingest/ · infra/ (db, repos, whisper)
```
La composición de dependencias se hace solo en `api/main.py` y `cli.py`.

## 4. Base de datos — clases (SQLAlchemy 2.0 + pgvector-python)

![infra-modelo-er](img/infra-modelo-er.svg)

<sub>Fuente editable: [`img/infra-modelo-er.mmd`](img/infra-modelo-er.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


| Clase | Restricciones / notas |
|---|---|
| `Song` | `UNIQUE(source, external_id)`. Si cambia `content_hash` → se recalcula `clean_text` y su embedding |
| `SongEmbedding` | PK `(song_id, model_name)`: permite varios modelos. Idempotente: solo se vectoriza si no existe o el hash difiere |
| `SearchLog` | Fuente de datos de Experimentos (latencias por modelo y origen) |
| `ExperimentRun` | Trazabilidad: seed, parámetros, métricas y entorno de cada corrida |

- La matriz **TF-IDF no vive en la BD** (es dispersa): el indexer la guarda en `models/tfidf.joblib` y el servicio la carga una vez al arrancar.
- Esquema: `CREATE EXTENSION vector` + `Base.metadata.create_all` al arrancar el indexer (sin Alembic).
- Embeddings: búsqueda **exacta** `ORDER BY embedding <=> $q` (sin HNSW) → top 10 exacto, comparación justa con TF-IDF.

Consultas útiles para el informe:
```sql
SELECT model, origin, count(*), round(avg(latency_ms)::numeric, 1) AS ms
FROM search_log GROUP BY 1, 2;
```

## 5. Estructura

```
backend/
├── docker-compose.yml          # postgres+pgvector, search-service, indexer (profile tools)
├── .env.example
├── docs/                       # INFRA, PLAN, contract-proposal, fases/
├── data/raw/                   # respuestas crudas cacheadas (iTunes, LRCLIB)
├── data/canciones.csv          # dataset final (entregable)
├── models/                     # tfidf.joblib (generado)
├── experiments/                # configs/, queries_etiquetadas.json, results/
└── search-service/
    ├── Dockerfile
    ├── requirements.txt        # versiones fijas
    ├── app/{domain,nlp,retrieval,ingest,infra,services,api}/ + cli.py
    └── tests/
```

### Contrato de `data/canciones.csv`
`source, external_id, title, artist, album, genre, source_genre, year, duration_ms, cover_url, preview_url, external_url, lyrics, lyrics_source, language, seed_artist`

- `artist` = nombre tal como lo da iTunes (incluye colaboraciones: "Calvin Harris & Dua Lipa"); `seed_artist` = artista de la lista semilla (`data/seeds.yaml`), usado para estadísticas y balance.
- Generado por `python -m app.cli build-dataset --config /workspace/data/seeds.yaml` (seed 42, caché en `data/raw/`).

### API pública (contrato del front, `docs/api-contract.md`)
| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/api/health` | estado de postgres, pgvector y artefactos cargados |
| GET | `/api/search?q=&topK=10&relatedK=3` | `SearchResponse` |
| POST | `/api/search` `{query, topK, relatedK}` | `SearchResponse` |
| POST | `/api/search/audio` (multipart `file`) | `SearchResponse` + `transcription` — *propuesta* |

`SearchResponse` (idéntico a `src/services/types.ts`):
```json
{
  "query": "vivo por amarte",
  "results": [
    { "track": { "id": "123", "title": "…", "artist": "…", "album": "…",
                 "coverUrl": "…", "previewUrl": "…", "durationMs": 215000,
                 "genres": ["rock"], "year": 2004, "externalUrl": "…" },
      "score": 0.82 }
  ],
  "related": { "123": [ { "track": { "…": "…" }, "score": 0.61 } ] },
  "meta": { "model": "tfidf-cosine", "tookMs": 12, "candidates": 2400 }
}
```
Reglas: `results` exactamente `topK`, orden descendente · `related[id]` exactamente `relatedK` · nada de `related` en `results` · sin repetir entre grupos · `score` ∈ [0,1].
Campos extra (snippet, `model`, audio) → [contract-proposal.md](contract-proposal.md).

## 6. Puesta en marcha local

```bash
cd backend
cp .env.example .env
docker compose up -d postgres
docker compose run --rm search-service python -m app.cli build-dataset   # F1
docker compose run --rm search-service python -m app.cli index           # F2–F3, F8
docker compose up -d search-service
curl localhost:8000/api/health
```
Swagger: http://localhost:8000/docs · Front: `VITE_API_BASE_URL=http://localhost:8000` en el repo del front.

**Recursos estimados:** Qwen3-Embedding-0.6B ~1,2 GB RAM · Whisper `small` int8 ~0,5 GB · Postgres 256 MB.

## 7. Diferido (deploy)
VPS, Nginx Proxy Manager, HTTPS, dominio. Se retomará cuando F0–F9 estén verificadas en local.
