# Fase 03 — Modelo vectorial TF-IDF

> Flujo de datos de la fase (con *Numb* paso a paso): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-03 · Rama: `backend` · Commit: sin commit (pendiente de OK)

## 1. Qué se hizo
- **Objetivo:** representar cada canción como un vector TF-IDF unitario y poder puntuar cualquier consulta contra las 2100 con el coseno.
- **Requisito del PDF que cubre:** **R1** — "con un **modelo coseno vectorial** se deberá encontrar las 10 canciones más similares". La F3 construye el modelo; la F4 elige el top 10.
- **Resultado:** índice de 2100 canciones × 21 018 términos (0,43 % de celdas no nulas) en `models/tfidf.npz` + `models/tfidf.json`, construido en 0,29 s. Una consulta se puntúa contra las 2100 en **0,85 ms** (0,34 ms para vectorizar + 0,51 ms para el coseno).

| Archivo | Para qué |
|---|---|
| `app/retrieval/tfidf.py` | `TfidfIndex`: `fit`, `query_vector`, `scores`, `save`/`load` |
| `app/retrieval/build_index.py` | `songs.clean_text` → índice → artefacto (con sha256 del corpus) |
| `app/retrieval/tfidf_report.py` | gráficos del idf (distribución, más comunes, más distintivos) |
| `app/domain/ports.py` | puerto `Retriever` (`song_ids`, `scores(terms)`), que usará la F4 |
| `app/cli.py` | `index`, `tfidf-explain`, `tfidf-report` |
| `tests/script_oracle.py` | **tu script** "Sin pandas" en listas puras (bugs corregidos), usado como oráculo |
| `.gitignore` | `models/` (se regenera con `index`) |

**Corrección de la F1 encontrada en esta fase** (ver §7): `build_dataset.py` y `audit.py`, para eliminar la misma canción cuando llega desde dos artistas semilla.

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Implementación propia con las fórmulas de tu script | `TfidfVectorizer` de scikit-learn | sklearn usa ln, idf suavizado (`1+ln((1+N)/(1+df))`) y tf crudo; no son las fórmulas que se defienden |
| `scipy.sparse` (CSR) | listas o matriz densa | 44 M de celdas con el 99,57 % de ceros; con listas puras (como el script) tardaría minutos |
| Filas = canciones, columnas = términos | términos × documentos (como el script) | cada fila es un vector de canción: la consulta es un solo producto matriz-vector |
| Vocabulario ordenado alfabéticamente | orden de aparición | columnas estables y reproducibles |
| Términos con idf = 0 se eliminan de la matriz | guardarlos como ceros explícitos | mismo resultado matemático y menos memoria |
| **Artefacto npz + JSON** | joblib | **medido**: npz+JSON carga en 23 ms y joblib en 46 ms; ocupa 2,2 MB frente a 3,0 MB; es legible; no ejecuta código al cargarse |
| `corpus_sha256` dentro del artefacto | — | permite saber con qué `clean_text` se construyó el índice |
| Gráfico de "términos más distintivos" (máximo peso TF-IDF, df ≥ 3) | términos de idf más alto | cientos de términos empatan en el idf máximo (df = 1 o 2) y la lista salía arbitraria (alfabética: "zurd", "zulu"…) |

## 3. Pseudocódigo
```
fit(docs, ids):
    términos ← ordenar(unión de docs)
    tf[d, t] ← conteo de t en docs[d]                      # CSR, filas = canciones
    df[t] ← nº de d con tf[d, t] > 0
    idf[t] ← log10(N / df[t])
    w[d, t] ← (1 + log10(tf[d, t])) · idf[t]               # solo donde tf > 0
    M[d] ← w[d] / ‖w[d]‖₂                                  # 0 si ‖w[d]‖ = 0

scores(consulta):
    q[t] ← (1 + log10(tf_q[t])) · idf[t]   para t ∈ consulta ∩ términos
    q̂ ← q / ‖q‖₂
    devolver clip(M · q̂, 0, 1)                             # coseno contra cada canción
```
Diagrama: [PIPELINE.md](PIPELINE.md).

## 4. Cómo se probó

**Tests (TDD): rojo → verde.** Rojo inicial: `ModuleNotFoundError: app.retrieval.tfidf` ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)). Verde final: **132/132** (F0–F3) ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)).

| Test | Qué garantiza |
|---|---|
| `test_vocabulary_df_and_idf_match_the_hand_calculation`, `test_document_vectors_match_the_hand_calculation` | mini corpus de 3 canciones **calculado a mano** (valores en el propio test, con 6 decimales) |
| `test_matches_the_pure_list_version_of_the_script_on_a_random_corpus` | **tu script en listas puras** y la versión vectorizada coinciden: matriz unitaria y matriz de cosenos con diferencia < 10⁻¹², sobre un corpus aleatorio de 25 canciones (seed 42) |
| `test_document_vectors_are_unit_length`, `test_scores_are_cosines_between_zero_and_one`, `test_a_document_is_most_similar_to_itself` | propiedades del modelo |
| `test_query_is_weighted_with_the_same_formula_and_ignores_unknown_terms`, `test_query_without_known_terms_scores_zero_everywhere` | consultas |
| `test_term_in_every_document_has_zero_idf`, `test_empty_document_stays_a_zero_vector` | casos límite |
| `test_save_and_load_round_trip_gives_identical_scores` | el artefacto npz+JSON |
| `test_build_index.py` (2, integración) | índice desde la BD, determinista |
| `test_tfidf_report.py` (3) | términos de idf más bajo, más distintivos y gráficos |
| `test_the_same_song_reached_from_two_seed_artists_is_kept_once` (F1) | corrección de los duplicados entre artistas semilla |

**Incidencias durante el TDD (registradas con honestidad):**
- `test_tfidf_report`: la primera especificación ("términos de idf más alto") era poco informativa y falló con datos que la contradecían; se rediseñó como "más distintivos" con su propio rojo (`ImportError`) antes de implementarla. Después el fixture tenía **empates** (otras canciones con un único término con peso, porque `oh` tiene idf 0): se corrigió el **dato**, no la aserción.
- La invariante nueva de `dataset-audit` (misma canción en dos artistas semilla) se escribió junto con su implementación: su rojo no está confirmado.
- La redacción de la comparación de carga ("joblib es 0.5× más rápido") era confusa en la primera medición y se corrigió.

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | el modelo es determinista. Oráculo: corpus aleatorio `random.Random(42)`; consultas para medir: 500 títulos con `random.Random(42)` |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16` |
| Repeticiones (N) | 5, tras 1 de calentamiento |
| Resultado | **5/5** reconstrucciones del índice idénticas (sha256 de matriz, idf, términos e ids: `c18dbd26cd41a57d…`) |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | numpy 2.5.5 · scipy 1.18.1 · joblib 1.6.0 (solo para comparar) |

**Tiempos** ([`evidencia/timings.csv`](evidencia/timings.csv))
| Operación | Media | Desv. | N |
|---|---|---|---|
| Construir el índice (2100 canciones) | 291,7 ms | 32,2 ms | 5 |
| **Cargar artefacto npz + JSON** | **23,2 ms** | 2,1 ms | 5 |
| Cargar el mismo índice con joblib (comparación) | 45,9 ms | 2,5 ms | 5 |
| Vectorizar 1 consulta | 0,340 ms | 0,011 ms | 5 |
| Coseno de 1 consulta contra 2100 canciones | 0,508 ms | 0,013 ms | 5 |

Tamaño en disco: npz+JSON 2,21 MB · joblib 2,99 MB.

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| Specs de la PC | ![](img/01-env.png) |
| TDD rojo | ![](img/02-pytest-rojo.png) |
| TDD verde 132/132 | ![](img/03-pytest-verde.png) |
| `index` | ![](img/04-index.png) |
| Reproducibilidad y tiempos (npz+JSON vs joblib) | ![](img/05-reproducibilidad-tiempos.png) |
| `tfidf-explain` (amor, oh, yeah, numb, rot) | ![](img/06-tfidf-explain.png) |
| *Numb* paso a paso + consultas | ![](img/07-ejemplo-numb.png) |
| Blast radius | ![](img/08-blast-radius.png) |
| Corrección de los duplicados de la F1 | ![](img/09-correccion-duplicados-f1.png) |
| Distribución del idf | ![](img/tfidf-idf-distribucion.png) |
| idf más bajo / términos más distintivos | ![](img/tfidf-idf-extremos.png) |

## 6. Cómo probarlo tú
Desde `backend/`, con Postgres levantado (`docker compose up -d postgres`):
```bash
# 1. Reconstruir la imagen (incluye scipy) y correr los tests
docker compose build search-service
docker compose run --rm search-service pytest -q
# → "132 passed"

# 2. Construir el índice
docker compose run --rm search-service python -m app.cli index
# → "canciones=2100  términos=21018 … pendientes de preprocesar=0" y aparecen models/tfidf.npz y models/tfidf.json

# 3. Ver df e idf de términos (escribe el término ya preprocesado: 'rot' para "roto")
docker compose run --rm search-service python -m app.cli tfidf-explain amor oh numb
# → amor: df=129 idf=1.2116 · oh: df=654 idf≈0.51 · numb: df=17 idf=2.0918, y las canciones con más peso

# 4. Abrir el artefacto legible
python3 -c "import json; d=json.load(open('models/tfidf.json')); print(d['meta']); print(d['idf'][d['terms'].index('amor')])"
# → metadatos (n_docs 2100, fórmula, corpus_sha256) y 1.2116…
```

## 7. Blast radius y pendientes
- **Hecho del que depende la F4:** el índice devuelve la canción correcta: fila `i` ↔ `song_ids[i]` ↔ canción de la BD. Un desfase daría canciones equivocadas sin ningún error. **Probado ejecutándolo** ([`evidencia/blast-radius.txt`](evidencia/blast-radius.txt)):
  1. Cada canción, buscada con su propio `clean_text`, es la **única** con coseno 1,0: **2100/2100**.
  2. Cada título, como consulta (pipeline F2), puntúa > 0 en su canción: **2100/2100**.
  3. Título + artista como consulta → la canción correcta queda **1.ª en el 74,9 %** y en el **top 10 en el 96,0 %** (mediana 1.ª, peor caso 63.ª).
  4. idf: `yeah` 0,49 · `oh` 0,51 · `love` 0,51 · `amor` 1,21 · `corazon` 1,29 · `numb` 2,09.
- **Bug de la F1 encontrado aquí y corregido:** la primera corrida del punto 1 dio 2092/2100 con **8 empates en 1,0**: 4 canciones estaban **duplicadas** ("So Far Away", "Follow", "On Repeat"…). Son colaboraciones entre dos artistas semilla (Martin Garrix & David Guetta, Martin Garrix & Zedd, Robin Schulz & David Guetta) y cada uno tomó una edición distinta de iTunes. La deduplicación de la F1 trabajaba dentro de cada artista y la auditoría solo comparaba (artista semilla, título).
  - **Corrección:** clave global `song_key = sha256(título normalizado + letra)`. Se descartan como `duplicate_other_seed` (4) y el artista toma otra canción, así que siguen siendo 700 por género. Hay una invariante nueva en `dataset-audit`.
  - **Cadena regenerada:** `build-dataset` → `dataset-audit` OK → `load-songs` (10 insertadas / 10 borradas) → `preprocess` (solo 10) → `index`.
  - F1 vuelve a ser reproducible 5/5 (sha256 del CSV nuevo). Ver [`evidencia/correccion-duplicados-f1.txt`](evidencia/correccion-duplicados-f1.txt).
- **Qué podría romper:**
  - Si cambia `clean_text` (nuevo preprocesamiento o letras) hay que volver a ejecutar `index`. El `corpus_sha256` del artefacto permite detectar un índice desactualizado; la F6 debería verificarlo al arrancar.
  - Canciones con letra corta y repetitiva dominan algunas consultas de una palabra (`numb` → *PROGRESSO* antes que *Numb*). Hay que decidir en la F4 si se da más peso al título.
- **Pendientes:** commit de la F3 (incluye la corrección de la F1 y el `canciones.csv` nuevo); esperando OK.
