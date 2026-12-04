# Fase 05b — Idioma, bigramas y género (ideas del equipo)

> Flujo de datos de la fase (con "corazon partio" paso a paso): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-04 · Rama: `feature/idioma-bigramas-genero` · Commit: `ca6c15c`

## 1. Qué se hizo
- **Objetivo:** incorporar al buscador y al recomendador las ideas de las ramas de Alan (`proto_backend`) y Katsuro (`back/motor-busqueda-api`) que **mejoran los resultados medidos**, sin salir del modelo coseno vectorial TF-IDF que pide la rúbrica.
- **Requisitos del PDF que cubre:** **R2** (top 10 por coseno + 3 recomendaciones). No agrega requisitos nuevos: mejora la calidad de la búsqueda (F4) y de las recomendaciones (F5).
- **Cambios:**

| Idea | De quién | Archivo |
|---|---|---|
| **Prefijo de idioma** en cada término (`es:parti` ≠ `en:parti`) | Alan | [`app/nlp/preprocess.py`](../../../search-service/app/nlp/preprocess.py) |
| **Bigramas** de stems contiguos de la misma línea (`es:music_liger`) | Alan / Katsuro | [`app/nlp/preprocess.py`](../../../search-service/app/nlp/preprocess.py) |
| **Mismo género primero** en las recomendaciones | Alan | [`app/retrieval/recommender.py`](../../../search-service/app/retrieval/recommender.py) |
| **Filtro de género** elegido por quien busca (`--genre`) | Katsuro | [`app/services/search_service.py`](../../../search-service/app/services/search_service.py), [`app/cli.py`](../../../search-service/app/cli.py) |
| `SongRepository.genres()` (id → género) | — | [`app/domain/ports.py`](../../../search-service/app/domain/ports.py), [`app/infra/repositories.py`](../../../search-service/app/infra/repositories.py) |

La fórmula TF-IDF (F3) y el peso del título (α = 0,9, F4) **no cambian**.

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo (medido) |
|---|---|---|
| Prefijo de idioma `es:`/`en:` en documento y consulta | vocabulario compartido (F2) | Snowball("partio") = Porter("party") = `parti`: "corazon partio" traía *Run it Up* y *House Party* de Marshmello. Con prefijo, el top 3 es *Corazones Rojos*, *Coma* y *Corazón Delator*. En MSD (todo en inglés) la búsqueda por letra sube R@1 0,620 → 0,730 solo con el prefijo |
| Bigramas dentro de la misma línea | solo unigramas; bigramas que crucen versos (Katsuro) | Jamendo + 2100: verso R@1 **0,502 → 0,904**. Un bigrama entre dos versos une palabras que nunca fueron frase |
| Bigramas después de quitar stopwords | antes (para capturar "te quiero") | mismo criterio para documento y consulta; "te quiero" se encuentra por `quier` y el título |
| Recomendar primero del mismo género y completar con el resto | coseno puro (F5); K-Means (Katsuro) | recomendaciones del mismo género: corpus **81,9 % → 100 %**, Jamendo 0,108 → 0,550. K-Means descartado: la rúbrica pide coseno vectorial |
| La lista de recomendaciones se muestra por coseno ↓ | mostrar en el orden de elección | el género decide **qué** entra; el número que se ve siempre baja (en la rama de Katsuro el score mostrado no era el que ordenaba) |
| Filtro de género como parámetro explícito | adivinar el género con reglas de intención (Alan) | las reglas de Alan inflan su propia métrica: medido en su entorno, P@10 híbrido **0,99 → 0,52** al apagarlas (la relevancia de su evaluación es la misma tabla de reglas) |
| Índice de recomendación **con** artista | sin artista ni muletillas (Katsuro) | MSD vs Last.fm: hit@3 **0,064 → 0,022** al quitar el artista; en Jamendo no cambia nada |
| Idioma de cada término = idioma de la **canción** | detectar el idioma por línea (Alan) | 346 versos escritos en el otro idioma de su canción: top 1 **0,908 → 0,832** con detección por línea. `en:corazon` es raro (idf alto) y distingue a la canción; `es:corazon` lo comparten cientos. La consulta ya prueba los dos idiomas |
| `TextPreprocessor(bigrams=False)` | bigramas fijos | permite repetir la ablación |

## 3. Diagrama
![pipeline](img/pipeline.svg)

<sub>Fuente editable: [`img/pipeline.mmd`](img/pipeline.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

## 4. Cómo se probó
**Tests (TDD): rojo → verde.** Los tests nuevos y actualizados, corridos contra el código **anterior**: 28 fallan + 3 errores ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)). Con el código nuevo: **198/198** ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)) + **6/6 sobre el corpus real** ([`evidencia/pytest-corpus.txt`](evidencia/pytest-corpus.txt)).

| Test | Qué garantiza |
|---|---|
| `test_preprocess.py` (+9) | prefijo en documento y consulta; `partio` (es) y `party` (en) ya no chocan; bigramas solo dentro de una línea; la consulta genera el mismo bigrama que el documento; se pueden apagar; un verso en el otro idioma conserva el idioma de la canción |
| `test_recommender.py` (+4) | mismo género primero aunque tenga menor coseno; el resto solo completa; la lista se muestra por coseno ↓; se mantienen "sin repetir", "fuera del top" y "coseno > 0"; sin géneros = coseno puro |
| `test_search_service.py` (+4) | `genre=` deja solo ese género en orden de coseno; sin género compiten todos; género sin coincidencias → `no_match`; género desconocido → `ValueError` con los válidos |
| `test_repositories.py` (+1) | Postgres y memoria devuelven el mismo `genres()` |
| 6 tests de F2–F4 actualizados | el formato de los términos ahora lleva prefijo (y bigramas) |

**Incidencias (registradas con honestidad):**
- Se implementaron y midieron dos ideas que después se **retiraron** porque empeoraban: el índice de recomendación sin artista (Katsuro) y el idioma por línea (Alan). Sus números están en [`evidencia/ablacion-bigramas-artista-genero.txt`](evidencia/ablacion-bigramas-artista-genero.txt) y [`evidencia/ablacion-idioma-por-linea.txt`](evidencia/ablacion-idioma-por-linea.txt).
- En el blast radius, la comprobación "mismo género primero" se había escrito de forma que nunca podía fallar. Se quitó de la evidencia; esa propiedad la prueban `test_recommender.py` y la medición del corpus (348/348).

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | 42 (corpus-eval, benchmarks, muestra del blast radius) |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16` |
| Repeticiones (N) | 20 por consulta tras 1 de calentamiento (tiempos); benchmarks con sus YAML |
| Regeneración | `python -m app.cli preprocess --all` y `python -m app.cli index` |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | numpy 2.5.5 · scipy 1.18.1 · nltk 3.10.4 · SQLAlchemy 2.1.9 |

**Resultados antes → después**

Corpus (2100 canciones, seed 42; [`evidencia/consultas-antes.txt`](evidencia/consultas-antes.txt) → [`evidencia/consultas-despues.txt`](evidencia/consultas-despues.txt)):

| Medida | Antes | Después |
|---|---|---|
| Buscar por título: top 1 / MRR | 0,819 / 0,889 | **0,944 / 0,969** |
| Buscar por título + artista: top 1 | 0,908 | **0,960** |
| Buscar por un verso: top 1 / top 10 | 0,483 / 0,822 | **0,873 / 0,971** |
| Recomendaciones del mismo género (12 consultas) | 285/348 = 81,9 % | **348/348 = 100 %** |

Benchmarks externos ([`evidencia/benchmark-jamendo-antes-despues.txt`](evidencia/benchmark-jamendo-antes-despues.txt), [`evidencia/benchmark-msd-antes-despues.txt`](evidencia/benchmark-msd-antes-despues.txt)):

| Medida | Antes | Después |
|---|---|---|
| Jamendo + 2100: verso R@1 | 0,495 | **0,904** |
| Jamendo + 2100: verso corto (4 palabras) R@1 | 0,233 | **0,522** |
| Jamendo + 2100: título R@1 | 0,750 | **0,925** |
| MSD: título R@1 | 0,595 | **0,813** |
| MSD: palabras de la letra R@1 | 0,620 | 0,499 ⚠️ |
| MSD: recomendaciones vs Last.fm hit@3 | 0,108 | 0,064 ⚠️ |

⚠️ **Por qué baja MSD:** musiXmatch entrega la letra como **bolsa de palabras sin orden**. Ahí los bigramas unen palabras al azar: es un efecto del benchmark, no de letras reales. Ablación sin bigramas en MSD: letra R@1 0,730 y hit@3 0,108 (igual que antes). En letras con orden (Jamendo, nuestro corpus) los bigramas son la mayor mejora.

**Tiempos** ([`evidencia/timings.csv`](evidencia/timings.csv), N = 20)
| Operación | Media | Desv. |
|---|---|---|
| Búsqueda completa con recomendaciones ("corazon partio") | 24,55 ms | 0,45 |
| Búsqueda completa ("musica ligera") | 24,84 ms | 0,47 |
| Búsqueda con `--genre electronic` | 8,41 ms | 0,65 |
| F5 (referencia, antes de esta fase) | 16,07 ms | 0,18 |

El vocabulario pasa de 21 018 a 161 607 términos (los bigramas). La búsqueda sigue por debajo de 25 ms. Con `--genre` hay menos candidatas y menos recomendaciones que calcular.

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| TDD rojo (tests nuevos contra el código anterior) | ![](img/00-pytest-rojo.png) |
| TDD verde 198/198 | ![](img/01-pytest-verde.png) |
| `pytest -m corpus` 6/6 | ![](img/02-pytest-corpus.png) |
| `nlp-steps`: prefijo y bigramas | ![](img/03-nlp-steps.png) |
| "corazon partio" ya no trae canciones de "party" | ![](img/04-search-corazon-partio.png) |
| Filtro `--genre electronic` | ![](img/05-search-musica-ligera-electronic.png) |
| Género desconocido | ![](img/06-search-genero-invalido.png) |
| Jamendo antes → después | ![](img/07-benchmark-jamendo.png) |
| MSD antes → después | ![](img/08-benchmark-msd.png) |
| Ablación | ![](img/09-ablacion.png) |
| Blast radius | ![](img/10-blast-radius.png) |

## 6. Cómo probarlo tú
Desde `backend/`, con Postgres levantado (`docker compose up -d postgres`):
```bash
# 0. OBLIGATORIO tras actualizar la rama: el formato de los términos cambió
docker compose run --rm search-service python -m app.cli preprocess --all
docker compose run --rm search-service python -m app.cli index
# → "processed=2100" y "Índices TF-IDF → /workspace/models/tfidf y tfidf_title"

# 1. Tests
docker compose run --rm search-service pytest -q
# → "198 passed"
docker compose run --rm search-service pytest -m corpus
# → "6 passed"

# 2. El caso de "partió" / "party"
docker compose run --rm search-service python -m app.cli search "corazon partio" --k 5
# → 1. Corazones Rojos — Los Prisioneros, 2. Coma — Los Bunkers, 3. Corazón Delator — Soda Stereo

# 3. Ver los términos (prefijo + bigramas)
docker compose run --rm search-service python -m app.cli nlp-steps "Corazón partío de música ligera"
# → terminos ['es:corazon', 'es:parti', ..., 'es:music_liger']

# 4. Filtro de género
docker compose run --rm search-service python -m app.cli search "rock" --genre hiphop
# → solo canciones (hiphop); con --genre pop → "género desconocido 'pop'; válidos: electronic, hiphop, rock"
```

## 7. Blast radius y pendientes
- **Hecho del que depende que esto sea seguro:** que `songs.clean_text` y `models/` se regeneren con el nuevo formato. Un índice viejo (sin prefijo) con el código nuevo da coseno 0 con **cualquier** consulta. **Probado con:** [`evidencia/blast-radius.txt`](evidencia/blast-radius.txt) (`índice sin prefijo + consulta nueva → scores [0.0, 0.0]`). Si alguien olvida el paso 0, `pytest -m corpus` falla (todas las búsquedas quedan vacías).
- **Invariantes de F4/F5 con los cambios:** 890 consultas reales × 4 (sin género, rock, hiphop, electronic) = 32 020 grupos de recomendaciones. Todos cumplen: ≤ 3, fuera del top, sin repetir, coseno ∈ (0, 1], orden descendente. Con `--genre`, solo canciones de ese género.
- **Contrato con el front:** el formato de `related` y de los resultados no cambia. El filtro de género todavía no está en la API (llega en la F6); habría que proponerlo en `docs/contract-proposal.md`.
- **Qué podría romper:**
  - **Coincidencias entre idiomas:** una palabra española de la consulta ya no coincide con su forma inglesa. Por ejemplo, "musica" no encuentra "music", así que `musica ligera --genre electronic` da 2 resultados en vez de *Music:Response*. Es lo buscado (es lo que arregla "partió/party"), pero hay que explicarlo.
  - Artefactos más grandes: vocabulario ×7,7 por los bigramas.
- **Pendientes:**
  - Exponer `genre` en `GET /api/search` (F6) y proponerlo en el contrato.
  - Actualizar las tablas del informe de la F9 (Exp. 01) con estos números.
