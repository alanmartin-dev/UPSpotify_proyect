# UPSpotify

Buscador y recomendador de canciones con **similitud coseno**. Escribes (o cantas) un trozo de letra, un título o un artista, y la app devuelve las **10 canciones más parecidas**. Cada una trae **3 recomendaciones** que no están en ese top 10.

La búsqueda se hace con dos modelos que puedes comparar:
- **TF-IDF** propio (el modelo principal);
- embeddings de un LLM, **Qwen3-Embedding**.

| Carpeta | Qué hay |
|---|---|
| [`frontend/`](frontend/README.md) | Interfaz web (React + Vite) |
| [`backend/`](backend/) | API de búsqueda y recomendación (Python + FastAPI + PostgreSQL/pgvector) |
| [`backend/docs/`](backend/docs/PLAN.md) | Documentación por fase: decisiones, diagramas, pruebas y mediciones |
| [`docs/`](docs/api-contract.md) | Contrato de la API entre front y back |

---

## Requisitos

- **Docker** con Docker Compose v2:
  - Linux: Docker Engine;
  - Windows/macOS: Docker Desktop.
- **RAM:** ~6 GB libres. El modelo Qwen3 ocupa ~4 GB y Whisper, para la voz, ~1 GB.
- **Disco:** ~5 GB:
  - imágenes: ~0,8 GB;
  - modelos que se descargan la primera vez: ~1,7 GB;
  - Docker y la base de datos: el resto.
- **Internet**, solo la primera vez, para descargar imágenes y modelos.
- **No hace falta GPU** ni instalar Python o Node.

## Puesta en marcha (desde cero)

Todos los comandos se ejecutan **dentro de la carpeta `backend/`**. En Windows usa PowerShell o Git Bash; en PowerShell cambia `cp` por `copy`.

```bash
git clone https://github.com/alanmartin-dev/proyecto_ml_front.git
cd proyecto_ml_front/backend
```

**1. Configuración**

```bash
cp .env.example .env
```

Si el puerto **8000** ya está ocupado en tu PC, cambia `API_HOST_PORT` en `.env` (por ejemplo a `8010`).

**2. Construir las imágenes** (unos minutos la primera vez)

```bash
docker compose build
```

**3. Base de datos y canciones**

```bash
docker compose up -d postgres
docker compose run --rm search-service python -m app.cli load-songs
docker compose run --rm search-service python -m app.cli preprocess
docker compose run --rm search-service python -m app.cli index
```

| Comando | Qué hace | Debes ver |
|---|---|---|
| `load-songs` | Carga las 2100 canciones de `data/canciones.csv` en PostgreSQL | `inserted=2100` |
| `preprocess` | Limpia las letras: minúsculas, stopwords, stemming | `processed=2100` |
| `index` | Construye el índice TF-IDF en `models/` | `canciones=2100 términos=161607` |

**4. Vectores de Qwen3 (embeddings)**

```bash
docker compose run --rm search-service python -m app.cli embed-import
```

Carga los 2100 vectores ya calculados que vienen en el repo (`data/embeddings/qwen3.npz`). Tarda unos segundos. Debes ver `importados=2100 … sin vector en el archivo=0`.

Si prefieres calcularlos tú mismo, usa `python -m app.cli embed --model qwen3`. Tarda ~100 min en CPU y da el mismo resultado.

**5. Descargar los modelos** (~1,7 GB, solo la primera vez)

```bash
docker compose run --rm search-service python -c "from app.embeddings.model import load_embedder; from app.speech.whisper import WhisperTranscriber; load_embedder('qwen3'); WhisperTranscriber('small'); print('modelos listos')"
```

Este paso descarga Qwen3-Embedding y Whisper a `models/hf`. Sin él, la API los descargaría al arrancar y podría no estar lista a tiempo.

**6. Levantar la API y la web**

```bash
docker compose up -d api web
```

Cuando termine, abre **http://localhost:5173**.

Para comprobar la API: http://localhost:8000/api/health (usa tu `API_HOST_PORT` si lo cambiaste). Debes ver `"songs":2100` y `"models":["tfidf","embed"]`.

Para apagar todo: `docker compose down`. Los datos se conservan; `docker compose down -v` también borra la base de datos.

---

## Qué probar

**Búsqueda con TF-IDF vs con el LLM (Qwen3)**

La web usa TF-IDF por defecto. Para cambiar de modelo, abre una de estas direcciones una vez. La elección se recuerda en el navegador.

| Modelo | Abre |
|---|---|
| Qwen3-Embedding (LLM) | http://localhost:5173/?model=embed |
| TF-IDF | http://localhost:5173/?model=tfidf |

En la página de resultados, debajo de las canciones, aparece qué modelo respondió (`tfidf-cosine …` o `embed-cosine · Qwen3-Embedding-0.6B`).

Ejemplos de consultas:
- un verso: `yo te prefiero fuera de foco`;
- un título: `De Música Ligera`;
- título y artista: `Digital Love Daft Punk`;
- algo que no existe: `asdfgh qwerty`. Con TF-IDF sale "No se encontraron canciones relacionadas" (ninguna letra tiene esas palabras); con Qwen3 siempre devuelve 10, porque los embeddings siempre encuentran algo "parecido".

**Búsqueda por voz**

- El botón del micrófono graba hasta 30 s y busca con lo que entendió Whisper. Mientras hablas se muestran las palabras.
- En el reproductor, **"Buscar con este fragmento"** usa los 30 s de audio de la canción que suena.
- El micrófono solo funciona en `localhost` o con https.

**La API directamente**

```bash
curl "http://localhost:8000/api/search?q=yo%20te%20prefiero%20fuera%20de%20foco&model=embed"
curl "http://localhost:8000/api/search?q=yo%20te%20prefiero%20fuera%20de%20foco&model=tfidf&genre=rock"
```

Parámetros:
- `q`: la consulta;
- `model`: `tfidf` o `embed`;
- `genre`: `rock`, `hiphop` o `electronic`;
- `topK` y `relatedK`.

Por voz: `POST /api/search/audio` con el archivo en el campo `file`. El contrato completo está en [`docs/api-contract.md`](docs/api-contract.md) y [`docs/contract-proposal.md`](docs/contract-proposal.md).

**Desde la consola** (sin la web)

```bash
docker compose run --rm search-service python -m app.cli search "yo te prefiero fuera de foco"
```

---

## Configuración (`backend/.env`)

| Variable | Por defecto | Para qué |
|---|---|---|
| `API_HOST_PORT` | `8000` | Puerto de la API en tu PC |
| `WEB_HOST_PORT` | `5173` | Puerto de la web |
| `EMBED_MODEL` | `qwen3` | `off` = sin embeddings: ahorra ~4 GB de RAM y `?model=embed` responde 503 |
| `WHISPER_MODEL` | `small` | `off` = sin búsqueda por voz; `base` o `tiny` = más ligeros y menos precisos |

## Reproducir las pruebas y las mediciones

Todos los experimentos usan seed 42 y guardan sus resultados en `backend/experiments/results/`.

```bash
docker compose run --rm search-service pytest                    # tests rápidos
docker compose run --rm search-service pytest -m integration     # contra PostgreSQL
docker compose run --rm search-service pytest -m corpus          # sobre las 2100 canciones
docker compose run --rm search-service python -m app.cli corpus-eval
```

| Medición | Comando | Duración aprox. |
|---|---|---|
| TF-IDF vs MiniLM (BERT) vs Qwen3 | `python -m app.cli embed --model minilm`, después `python -m app.cli embed-eval experiments/configs/embed-compare.yaml` | ~2 h |
| Búsqueda por voz con 60 fragmentos de iTunes | `python -m app.cli voice-eval experiments/configs/voice-previews.yaml` | — |
| Benchmarks externos (JamendoLyrics, MSD) | `python -m app.cli benchmark-download`, después `python -m app.cli experiment experiments/configs/benchmark-jamendo.yaml` (o `benchmark-msd.yaml`) | — |

Cada comando se ejecuta con `docker compose run --rm search-service …`. Los benchmarks no vienen en el repo; `benchmark-download` los baja (~170 MB) y verifica su sha256.

Resultados de referencia y cómo se obtuvieron: [`backend/docs/fases/`](backend/docs/fases/). Por ejemplo, F8 embeddings está en [`fase-08-embeddings`](backend/docs/fases/fase-08-embeddings/).

## Problemas comunes

| Síntoma | Solución |
|---|---|
| `port is already allocated` | Cambia `API_HOST_PORT`, `WEB_HOST_PORT` o `POSTGRES_HOST_PORT` en `.env` |
| `dependency failed to start: container … api … is unhealthy` | La API no terminó de cargar a tiempo. Haz el paso 5 y vuelve a `docker compose up -d api web`. Para ver qué pasa: `docker compose logs api` |
| `faltan … vectores … ejecuta python -m app.cli embed` | Falta el paso 4 (`embed-import`) |
| `Permission denied` en `models/` o `data/` (Linux) | Tu usuario no es el 1000. Ejecuta `export UID GID=$(id -g)` antes de los comandos de `docker compose` |
| La API se cierra sin mensaje (falta de memoria) | Pon `EMBED_MODEL=off` o `WHISPER_MODEL=base` en `.env` y reinicia con `docker compose up -d api` |
| El micrófono no pide permiso | Abre la web en `http://localhost:5173`, no por la IP de la red |
