# Pipeline — Experimento 01: Benchmarks externos (JamendoLyrics + MSD)

> De los archivos del benchmark a las métricas. Bitácora y resultados: [README.md](README.md)

## Vista general
![pipeline-general](img/pipeline-general.svg)

<sub>Fuente editable: [`img/pipeline-general.mmd`](img/pipeline-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

**Ejemplos que se siguen:** la canción española de Jamendo **"Baila" — ALFONSO LUGO** y una canción cualquiera de MSD.

## Pasos

### 1. Descargar y verificar
- **Implementado en:** [`app/benchmarks/download.py`](../../../../search-service/app/benchmarks/download.py) → `download_all()`
- **Entrada:** URLs públicas (Hugging Face y millionsongdataset.com). **Salida:** 5 archivos en `data/raw/benchmarks/{jamendo,msd}/`, con un **sha256 fijo** (si alguno cambia, el experimento se detiene).

  | Archivo | Tamaño | Contenido |
  |---|---|---|
  | `jamendo/metadata.jsonl` | 2 MB | 79 canciones (de, en, es, fr): título, artista, género, idioma, `text` (letra por líneas) |
  | `msd/mxm_dataset_test.txt.zip` | 4,8 MB | 27 143 letras: `TRxxx,mxm_id,idx:cnt,…` sobre un vocabulario de 5000 palabras ya con stemming |
  | `msd/mxm_779k_matches.txt.zip` | 31 MB | `tid<SEP>artista MSD<SEP>título MSD<SEP>mxm_id<SEP>artista<SEP>título` |
  | `msd/lastfm_test.zip` | 138 MB | un JSON por canción: `{"similars": [["TRyyy", 0.97], …]}` |

### 2. Leer → `SongRecord`
- **Implementado en:** [`app/benchmarks/datasets.py`](../../../../search-service/app/benchmarks/datasets.py)
- `SongRecord` es el mismo modelo que entrega la BD a la búsqueda, así que el resto del pipeline no distingue de dónde vienen las canciones.

  | Lector | Regla | Ejemplo |
  |---|---|---|
  | `load_jamendo` | solo `es` y `en`; id = 1 000 000 + n | `Baila — ALFONSO LUGO (Pop, es)`, letra "que bueno que swipeaste a la derecha mama…" |
  | `load_msd` | la bolsa `idx:cnt` se expande (índice desde **1**): `2:19` → "the" × 19; se descartan las canciones sin título en *matches*; id = 2 000 000 + n; idioma `en` | `TRAABRX12903CC4816` → "the the … you you …" |
  | `load_lastfm_similars` | solo similares que **también** están en el corpus | de 27 143 canciones, 19 738 tienen al menos un similar dentro |
  | `load_upspotify_csv` | `data/canciones.csv`, ids 1…2100 | las 2100 distractoras |

### 3. Pipeline del proyecto en memoria
- **Implementado en:** [`app/benchmarks/pipeline.py`](../../../../search-service/app/benchmarks/pipeline.py) → `build_search_service()`
- Las mismas clases que [`cli.make_tfidf_search_service`](../../../../search-service/app/cli.py), cambiando solo de dónde salen las canciones:
  ```
  TextPreprocessor.song_document  → TfidfIndex (canción completa)   ┐
  TextPreprocessor.title_terms    → TfidfIndex (solo título)        ┴→ TitleBoostedRetriever (α = 0,9)
  SearchService(retriever, preprocesador, InMemorySongRepository, SnippetExtractor, TfidfRecommender)
  ```
- **Dónde queda:** en memoria. No escribe en la BD ni en `models/`, así que no altera el índice del corpus propio.

### 4. Consultas (búsqueda de un elemento conocido)
- **Implementado en:** [`app/benchmarks/queries.py`](../../../../search-service/app/benchmarks/queries.py) y `runner.jamendo_cases`

  | Tipo | Regla | Ejemplo real ("Baila") |
  |---|---|---|
  | título | `title` | `Baila` |
  | título + artista | `title artist` | `Baila ALFONSO LUGO` |
  | verso | cada línea **distinta** con ≥ 6 palabras | `que bueno que swipeaste a la derecha mama` |
  | verso corto | 4 palabras consecutivas de ese verso, con semilla `42:<id>:<línea>` | `bueno que swipeaste a` (id 1000020, semilla `42:1000020:0`) |
  | palabras de la letra (MSD) | 6 palabras de contenido distintas, con probabilidad ∝ frecuencia, semilla `42:<id>` | `soul mind time evil get deceiv` |

### 5. Puesto de la canción correcta
- **Implementado en:** [`app/benchmarks/metrics.py`](../../../../search-service/app/benchmarks/metrics.py) → `rank_of()`, `summarize_ranks()`
- `scores = TitleBoostedRetriever.scores(Query)`, el mismo cálculo que la búsqueda real.
- Puesto = canciones con score mayor, más las empatadas con id menor, más 1. Es el **mismo orden que `top_k`** de la F4.
- **Score 0 → no encontrada:** la F4 nunca devuelve canciones sin palabras en común.
- Métricas: **R@1** (sale primera), **R@10** (está en el top 10 que ve el usuario) y **MRR** (media de 1/puesto; no encontrada = 0).
- **Ejemplo real** (Jamendo + UPSpotify): el verso `for you to take your time` deja a su canción en el puesto 92. Tras quitar stopwords quedan `take` y `time`, que están en cientos de canciones.

### 6. Recomendación contra una verdad externa
- **Implementado en:** `runner.run_msd`, `runner._agreement` y `metrics.same_artist_baseline`
- Para una canción semilla `c`: `TfidfRecommender.recommend([c], k=3)`, la misma regla de la F5.
- **MSD:**
  - **acierto** = la recomendación está entre los similares de Last.fm de `c`;
  - hit@3 = al menos un acierto; precision@3 = aciertos / 3;
  - se compara con el **azar** (similares / 27 142) y con **3 canciones al azar del mismo artista**.
- **Jamendo:** % del mismo idioma y del mismo género, frente al azar (proporción de canciones con ese idioma o género).

### 7. Tiempos y resultados
- **Implementado en:** `runner._timings` y [`app/benchmarks/experiment.py`](../../../../search-service/app/benchmarks/experiment.py)
- Para cada operación (indexar, consultar, búsqueda completa y recomendar) se hace un calentamiento y luego **N = 5** repeticiones con `time.perf_counter`. Se guarda la media ± desviación por consulta.

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? |
|---|---|---|
| Archivos de los benchmarks | `data/raw/benchmarks/` | ❌ (`data/raw/`) |
| Configuración (seed, N, muestras, rutas) | `experiments/configs/benchmark-{jamendo,msd}.yaml` | ✅ |
| Métricas, tiempos, fallos, log, gráficos, specs y copia del YAML | `experiments/results/<exp>/<fecha UTC>/` | ❌ (se regenera) |
| Resumen de cada ejecución | tabla `experiment_runs` (Postgres): seed, params, metrics, env | — |
| Copia para la documentación | `docs/fases/fase-09-experimentos/01-benchmarks/evidencia/` | ❌ (`docs/`) |

## Comandos
```bash
docker compose run --rm search-service python -m app.cli benchmark-download
docker compose run --rm search-service python -m app.cli experiment experiments/configs/benchmark-jamendo.yaml
docker compose run --rm search-service python -m app.cli experiment experiments/configs/benchmark-msd.yaml
```
