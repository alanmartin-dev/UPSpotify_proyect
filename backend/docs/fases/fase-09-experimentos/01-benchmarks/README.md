# Experimento 01 — Benchmarks externos: JamendoLyrics (es/en) y MSD (musiXmatch + Last.fm)

> Flujo de datos del experimento (con ejemplos reales paso a paso): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminado · Fecha: 2026-12-04 · Rama: `feature/benchmark` (desde `backend` @ `2b8fd12`) · Commit: `fa3e8d3` (integrado a `backend`)

## 1. Qué se hizo
- **Objetivo:** comprobar con **datos externos**, que no son el corpus propio, si el modelo de recuperación hasta la F5 funciona como se espera. El modelo incluye:
  - el preprocesamiento de la F2;
  - el TF-IDF propio de la F3;
  - el top 10 por coseno con peso de título (α = 0,9) de la F4;
  - las 3 recomendaciones por coseno de la F5.
- **No se cambió nada del modelo.** El experimento arma **las mismas clases** en memoria (`app/benchmarks/pipeline.py`) sobre otras canciones.
- **Requisitos del PDF que respalda:** R2 (top 10 por coseno + 3 recomendaciones) y la evaluación experimental del informe.
- **Benchmarks:**

  | Benchmark | Qué trae | Qué se mide |
  |---|---|---|
  | **JamendoLyrics** ([Hugging Face `jamendolyrics/jamendolyrics`](https://huggingface.co/datasets/jamendolyrics/jamendolyrics)), subconjuntos **es + en** | 40 canciones (20 + 20) con letra completa línea por línea, género e idioma; licencias Creative Commons | búsqueda por título, título + artista, verso y verso corto; recomendación vs género e idioma |
  | **Million Song Dataset**: [musiXmatch](http://millionsongdataset.com/musixmatch/) (split de test) + [Last.fm](http://millionsongdataset.com/lastfm/) (split de test) | 27 143 letras como **bolsa de palabras** (top 5000) con título y artista; canciones **similares** según el comportamiento de los usuarios de Last.fm | búsqueda por título, título + artista y palabras de la letra; **recomendación vs los similares de Last.fm** |

- **Importante:** ninguno de los dos es un benchmark de "búsqueda por letra" con juicios de relevancia; un benchmark así no existe públicamente. JamendoLyrics es un benchmark de *alineación* letra-audio. Por eso se usa la evaluación estándar de **búsqueda de un elemento conocido**: cada consulta se construye a partir de **una** canción, esa canción es la respuesta correcta y se mide en qué puesto queda.

| Archivo | Para qué |
|---|---|
| `app/benchmarks/datasets.py` | lectores: Jamendo, musiXmatch + matches, Last.fm y `canciones.csv` → `SongRecord` |
| `app/benchmarks/queries.py` | consultas: versos distintos, verso corto y palabras de una bolsa de palabras |
| `app/benchmarks/metrics.py` | puesto con la regla de la F4 (score 0 = no encontrada), R@1, R@10, MRR, azar, título único/repetido y línea base del mismo artista |
| `app/benchmarks/pipeline.py` | el pipeline F2–F5 en memoria (mismas clases que `cli.make_tfidf_search_service`) |
| `app/benchmarks/runner.py` | los dos experimentos y los tiempos |
| `app/benchmarks/experiment.py` | entrada única por YAML; guarda resultados, gráficos y la fila en `experiment_runs` |
| `app/benchmarks/download.py` | descarga los archivos y verifica su sha256 |
| `experiments/configs/benchmark-{jamendo,msd}.yaml` | seed, N, tamaños de muestra y rutas |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Búsqueda de un elemento conocido (R@1, R@10, MRR) | precision@10 con juicios propios | no hay juicios de relevancia externos; con este método la respuesta correcta es objetiva |
| Jamendo **solo** y Jamendo **+ las 2100 de UPSpotify** | solo Jamendo | 40 canciones es demasiado fácil; con las 2100 de distractoras se mide en las condiciones reales del proyecto |
| Todos los versos distintos de ≥ 6 palabras | uno por canción | 636 consultas en vez de 40, lo que da cifras más estables |
| Verso corto = 4 palabras consecutivas | solo versos completos | simula a quien recuerda la letra a medias (y prepara la voz de la F7) |
| MSD: palabras de la letra = 6 palabras de contenido, con probabilidad ∝ frecuencia | versos | musiXmatch solo publica la bolsa de palabras: no hay orden |
| MSD: título separado en **único / repetido** | una sola cifra | en 27 mil canciones hay títulos repetidos ("Intro", versiones); con ellos el puesto 1 es imposible de garantizar |
| Recomendación vs Last.fm con **dos líneas base**: azar y **3 del mismo artista al azar** | solo el azar | ganarle al azar es fácil; la línea base del mismo artista muestra qué mide realmente Last.fm |
| Score 0 = "no encontrada" | ordenar también los score 0 | es la regla de la F4: la búsqueda real nunca devuelve canciones con score 0 |
| Solo split de **test** de MSD + Last.fm | train (1 GB) | 27 mil canciones bastan (13 veces el corpus propio) y la descarga es de 175 MB |

## 3. Pseudocódigo
```
para cada benchmark:
    canciones ← lector(archivos)                                # SongRecord, igual que la BD
    servicio  ← pipeline F2–F5 en memoria(canciones)              # mismas clases del proyecto
    para cada canción c y cada tipo de consulta:
        q ← consulta(c, tipo)                                     # título, verso, palabras…
        puesto ← posición de c en scores(q)  (score ↓, id ↑; score 0 → no encontrada)
    R@1, R@10, MRR por tipo (y por idioma o título único/repetido)
    recomendación: recs ← recommend([c], k=3)
        MSD:     ¿recs ∩ similares_LastFm(c)?  vs azar y vs 3 del mismo artista
        Jamendo: ¿mismo género / idioma que c?   vs azar
    tiempos: N = 5 repeticiones tras calentamiento
```

## 4. Cómo se probó

**Tests (TDD): rojo → verde.**
- Rojo inicial: `ModuleNotFoundError: app.benchmarks` ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)).
- Las 2 piezas que se agregaron después (título único/repetido y línea base del mismo artista) también se escribieron primero como test: fallaron por `ImportError` y después pasaron.
- Verde final: **181/181** ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)) + `pytest -m corpus` **6/6**.

| Test (`tests/test_benchmarks.py`, 13) | Qué garantiza |
|---|---|
| lectores (4) | Jamendo filtra es/en; musiXmatch expande la bolsa (índices desde 1) y une los títulos; Last.fm deja solo los similares dentro del corpus y el umbral; CSV numerado desde 1 |
| consultas (3) | versos distintos con ≥ 6 palabras; verso corto con palabras consecutivas y reproducible; la bolsa sin stopwords y reproducible |
| métricas (5) | puesto con empate por id y **score 0 = no encontrada**; R@1, R@10 y MRR con no encontradas; precisión del azar; título único/repetido; línea base del mismo artista |
| pipeline (1) | de punta a punta: "corazon roto" encuentra "Corazón Roto" con su fragmento, "xyzqwerty" devuelve `no_match` y el recomendador nunca devuelve la propia canción |

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | 42 (`random`, `numpy`; cada consulta tiene una semilla derivada `42:<id>:<línea>`) |
| Datos | 5 archivos con su **sha256 verificado** (`app/benchmarks/download.py`) |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16` |
| Repeticiones (N) | 5 para los tiempos, tras calentamiento |
| Determinismo | Jamendo ejecutado 2 veces → `metrics.json` **idéntico** y `fallos.csv` con el mismo sha256 (`da8a0f81…`) ✅ |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | numpy 2.5.5 · scipy 1.18.1 · nltk 3.10.4 · SQLAlchemy 2.1.9 |

## 5. Resultados

### 5.1 JamendoLyrics: búsqueda ([`evidencia/benchmark-jamendo-metrics.json`](evidencia/benchmark-jamendo-metrics.json))
- 40 canciones (20 es, 20 en), **0** de ellas ya estaban en UPSpotify.
- 1352 consultas: 40 por título, 40 por título + artista, 636 por verso y 636 por verso corto.

| Consulta | Solo Jamendo (40)<br/>R@1 · R@10 · MRR | **+ 2100 UPSpotify (2140)**<br/>R@1 · R@10 · MRR | es (2140)<br/>R@10 | en (2140)<br/>R@10 |
|---|---|---|---|---|
| título | 0,975 · 1,000 · 0,988 | 0,750 · **1,000** · 0,868 | 1,000 | 1,000 |
| título + artista | 1,000 · 1,000 · 1,000 | 0,950 · **1,000** · 0,975 | 1,000 | 1,000 |
| verso (≥ 6 palabras) | 0,918 · 0,997 · 0,952 | 0,495 · **0,847** · 0,612 | 0,940 | 0,764 |
| verso corto (4 palabras) | 0,722 · 0,950 · 0,812 | 0,233 · **0,590** · 0,349 | 0,711 | 0,481 |

- **Coincide con lo medido en el corpus propio** (F4, `corpus-eval`): título en el top 10 99,7 % vs **100 %** aquí, y verso 82,2 % vs **84,7 %** aquí. El modelo se comporta igual con canciones que nunca vio.
- **Versos en inglés < en español** (76 % vs 94 % en el top 10). Las letras pop en inglés repiten palabras comunes ("for you to take your time"); tras quitar stopwords quedan 1 o 2 términos frecuentes y muchas canciones los comparten.
- **No encontradas** (score 0): 2 versos de 636 están hechos solo de stopwords: "lo que fuimos tu y yo" y "but it's me most of all". Las stopwords no se indexan en la letra (F2), así que esas consultas no tienen ningún término con que coincidir.

### 5.2 JamendoLyrics: recomendación (solo Jamendo, 120 recomendaciones)
| Coincide con la canción de origen | Recomendado | Azar |
|---|---|---|
| mismo idioma | **98,3 %** | 48,7 % |
| mismo género | 10,8 % | 10,5 % |

Con 11 géneros en 40 canciones (Pop, Folk, Reggae…), la letra **no** predice el género de Jamendo: el resultado es igual al azar. En cambio, en el corpus propio (3 géneros muy distintos) había 73 % del mismo género (F5).

### 5.3 MSD (musiXmatch): búsqueda ([`evidencia/benchmark-msd-metrics.json`](evidencia/benchmark-msd-metrics.json))
27 143 canciones (13 veces el corpus propio); 1000 canciones de muestra (seed 42) → 3000 consultas.

| Consulta | Todas<br/>R@1 · R@10 · MRR | Título único (854)<br/>R@1 · R@10 | Título repetido (146)<br/>R@1 · R@10 |
|---|---|---|---|
| 6 palabras de la letra | 0,620 · **0,908** · 0,716 | 0,611 · 0,904 | 0,671 · 0,932 |
| título | 0,595 · **0,920** · 0,710 | 0,656 · 0,940 | 0,240 · 0,801 |
| título + artista | 0,825 · **0,989** · 0,887 | 0,856 · 0,993 | 0,644 · 0,966 |

- Con 13 veces más canciones, la canción correcta sigue en el top 10 en **≥ 90,8 %** de las consultas de cada tipo.
- Con título repetido, el puesto 1 por título es casi imposible: 24 %. Sumar el artista lo resuelve, y la canción queda en el top 10 el 96,6 % de las veces.
- Fallos típicos por título único: títulos de palabras comunes ("To the Bone", "Together Forever") y sufijos como "Beautiful Day **(Live)**", el mismo efecto que los "(feat. …)" ya anotados como mejora.

### 5.4 MSD: recomendación vs Last.fm (2000 canciones semilla, en promedio 7,7 similares dentro del corpus)
| | hit@3 (≥ 1 acierto) | precision@3 |
|---|---|---|
| azar | 0,09 % | 0,03 % |
| **TF-IDF coseno (nuestro)** | **10,8 %** | **3,7 %** (**131 veces el azar**) |
| 3 canciones del mismo artista al azar | 18,9 % | 6,8 % |

- El recomendador encuentra señal real: **131 veces más precisión que el azar**.
- **Pero la línea base del mismo artista lo supera.** Last.fm define "similar" por **comportamiento de escucha** (scrobbles, tags y audio), no por la letra. Ese comportamiento se agrupa mucho por artista: en promedio, un 18,5 % de los similares de cada canción son del mismo artista. El 44 % de nuestras recomendaciones son del mismo artista porque el nombre del artista forma parte del documento (F2).
- **Lectura correcta:** el PDF pide "las tres canciones más similares" con el **modelo coseno vectorial** sobre el texto. Eso es lo que se mide y funciona. Parecerse en la letra no es lo mismo que gustarle a la misma gente. Para el informe, este benchmark es la comparación natural con los **embeddings de la F8**, que capturan significado y no solo palabras.

### 5.5 Tiempos (N = 5, media ± desv.) ([`evidencia/*-timings.csv`](evidencia/))
| Operación | Jamendo + UPSpotify (2140) | MSD (27 143) |
|---|---|---|
| indexar (2 índices TF-IDF, incluye preprocesar) | 562 ± 7 ms | 3790 ± 43 ms |
| una consulta (preprocesar + coseno con todo el corpus) | 1,24 ± 0,00 ms | 4,68 ± 0,08 ms |
| búsqueda completa (top 10 + fragmentos + 30 recomendaciones) | 11,9 ± 0,1 ms | 66,6 ± 0,5 ms |
| 3 recomendaciones para 1 canción | 0,68 ± 0,00 ms | 6,22 ± 0,03 ms |

El costo crece linealmente con el tamaño del corpus: 12,7 veces más canciones dan 5,6 veces más tiempo de búsqueda completa. Con 27 mil canciones sigue por debajo de 70 ms.

## 6. Capturas
| Qué muestra | Imagen |
|---|---|
| Specs de la PC | ![](img/01-env.png) |
| TDD rojo | ![](img/02-pytest-rojo.png) |
| TDD verde 181/181 | ![](img/03-pytest-verde.png) |
| Log del experimento Jamendo | ![](img/04-log-jamendo.png) |
| Log del experimento MSD | ![](img/05-log-msd.png) |
| Jamendo: búsqueda solo y con distractoras | ![](img/06-jamendo-busqueda.png) |
| MSD: búsqueda | ![](img/07-msd-busqueda.png) |
| MSD: recomendación vs Last.fm | ![](img/08-msd-recomendacion.png) |

## 7. Cómo probarlo tú
Desde `backend/`, con Postgres levantado (`docker compose up -d postgres`):
```bash
# 1. Descargar los benchmarks (~175 MB, una vez) y verificar el sha256
docker compose run --rm search-service python -m app.cli benchmark-download
# → "ok  jamendo/metadata.jsonl  sha256=a214dbc7…" × 5

# 2. Tests
docker compose run --rm search-service pytest -q
# → "181 passed"

# 3. Experimento JamendoLyrics (~1 min)
docker compose run --rm search-service python -m app.cli experiment experiments/configs/benchmark-jamendo.yaml
# → "[Jamendo + 2100 UPSpotify] verso   n= 636  R@1=0.495  R@10=0.847  MRR=0.612 …"

# 4. Experimento MSD + Last.fm (~2 min)
docker compose run --rm search-service python -m app.cli experiment experiments/configs/benchmark-msd.yaml
# → "palabras de la letra (6)  n=1000  R@1=0.620  R@10=0.908 …" y "'precision@3': 0.0373…"

# 5. Ver los resultados (metrics.json, timings.csv, fallos.csv, busqueda.png, recomendacion.png)
ls experiments/results/benchmark-jamendo/*/
```
Para cambiar las muestras, las palabras del verso corto o la seed, edita el YAML y vuelve a ejecutar; cada ejecución crea una carpeta nueva con la fecha.

## 8. Blast radius y pendientes
- **Hecho del que depende la conclusión:** que el benchmark evalúa **el mismo** pipeline que sirve la búsqueda real.
  - `pipeline.py` compone las mismas clases que `make_tfidf_search_service`.
  - El test de punta a punta pasa por el `SearchService` real.
  - Las cifras del corpus propio y las de Jamendo coinciden: verso en el top 10 82,2 % vs 84,7 %.
- **No se tocó** ningún archivo de F1–F5, salvo dos comandos nuevos en `app/cli.py`: `benchmark-download` y `experiment`. Siguen pasando 181 tests y 6 del corpus.
- **Límites del experimento:**
  - Jamendo tiene solo 40 canciones; las cifras por idioma (n = 20 canciones) son orientativas.
  - Las letras de MSD están preprocesadas por musiXmatch (top 5000 palabras, ya con stemming), así que no se prueban ni el fragmento ni el NLP en español.
  - Los títulos de MSD vienen del archivo de *matches* de musiXmatch.
- **Mejoras que este benchmark sugiere** (no aplicadas; necesitan tu decisión):
  1. quitar "(feat. …)", "(Live)" y "(Remastered)" del índice de títulos;
  2. versos hechos solo de stopwords: indexar también la letra completa sin quitar stopwords (canal aparte, como el título);
  3. en la F8, correr **estos mismos dos YAML** con embeddings para comparar.
- **Pendientes:** ninguno de este experimento. `experiments/results/` no se versiona (está en `.gitignore`): se regenera con `app.cli experiment`.
