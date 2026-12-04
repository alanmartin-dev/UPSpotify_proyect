# Pipeline — Fase 05b: Idioma, bigramas y género

> Cómo cambia el camino de una consulta con el prefijo de idioma, los bigramas, el filtro de género y las recomendaciones del mismo género. Bitácora: [README.md](README.md)

## Vista general
![pipeline](img/pipeline.svg)

<sub>Fuente editable: [`img/pipeline.mmd`](img/pipeline.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

**Ejemplo que se sigue:** la consulta **"corazon partio"**, que antes de esta fase devolvía primero *Run it Up* y *House Party* de Marshmello.

## Pasos

### 1. Términos de cada canción (índice)
- **Implementado en:** [`app/nlp/preprocess.py`](../../../search-service/app/nlp/preprocess.py) → `TextPreprocessor.song_document()` → `title_terms()` + `document()`
- **Entrada:** título, artista, letra e idioma de la canción (F1).
- **Salida:** lista de términos `"<idioma>:<stem>"` y, por cada línea, los bigramas de stems contiguos.
- **Ejemplo** (`nlp-steps "Corazón partío de música ligera"`, idioma `es`):
  ```
  stemming   ['corazon', 'parti', 'music', 'liger']
  terminos   ['es:corazon', 'es:parti', 'es:music', 'es:liger',
              'es:corazon_parti', 'es:parti_music', 'es:music_liger']
  ```
- Los bigramas **no cruzan saltos de línea**: "música\nligera" no genera `es:music_liger`.
- Todos los términos de la canción usan **su** idioma, también en versos escritos en otro idioma (ver README §2: detectar el idioma por línea empeoraba).
- **Dónde queda:** `songs.clean_text` (Postgres), con `python -m app.cli preprocess --all`.

### 2. Índices TF-IDF (sin cambios de fórmula)
- **Implementado en:** [`app/retrieval/build_index.py`](../../../search-service/app/retrieval/build_index.py) → `build_index()`
- La misma fórmula de la F3 (`1+log10(tf)`, `log10(N/df)`, L2, coseno = producto punto), ahora sobre los términos con prefijo y bigramas.
- **Ejemplo:** el vocabulario pasa de 21 018 a 161 607 términos. `es:parti` y `en:parti` son **dos columnas distintas**.
- **Dónde queda:** `models/tfidf.{npz,json}` y `models/tfidf_title.{npz,json}`, con `python -m app.cli index`.

### 3. Términos de la consulta
- **Implementado en:** `TextPreprocessor.query()` (contenido) y `query_all()` (título completo)
- El idioma de una consulta corta no es fiable: se generan los términos con **cada** stemmer, cada uno con su prefijo, más los bigramas de cada idioma.
- **Ejemplo:**
  ```
  'corazon partio' → ['es:corazon', 'es:parti', 'es:corazon_parti',
                      'en:corazon', 'en:partio', 'en:corazon_partio']
  ```
- `en:partio` (Porter) **no** es `en:parti` (Porter de "party"): ya no hay choque con las canciones de fiestas en inglés.

### 4. Puntaje y filtro de género
- **Implementado en:** [`app/services/search_service.py`](../../../search-service/app/services/search_service.py) → `SearchService.search(query, k, genre)`
- `score = 0,9 · coseno(canción completa) + 0,1 · coseno(título)` (F4, sin cambios).
- Con `genre`, las canciones de otro género quedan con score 0 y no compiten. Es un **filtro**: el orden sigue siendo el coseno. El género de cada canción se lee una sola vez de `SongRepository.genres()`.
- Género desconocido → `ValueError("género desconocido 'pop'; válidos: electronic, hiphop, rock")`.
- **Ejemplo:** top de "corazon partio" → *Corazones Rojos* (0,0723), *Coma* (0,0713), *Corazón Delator* (0,0705), *Cómo Te Extraño Corazón* (0,0637), *En el Muelle de San Blas* (0,0500).

### 5. Recomendaciones: mismo género primero
- **Implementado en:** [`app/retrieval/recommender.py`](../../../search-service/app/retrieval/recommender.py) → `TfidfRecommender.recommend()`
```
usadas ← ids del top
para cada canción c del top (en orden):
    candidatas ← orden(coseno(c, x) ↓, id ↑) con coseno > 0, x ≠ c, x ∉ usadas
    elegidas   ← (candidatas del género de c) + (candidatas de otros géneros), las k primeras
    recs[c]    ← elegidas ordenadas por coseno ↓          # lo que se muestra siempre baja
    usadas     ← usadas ∪ recs[c]
```
- El índice es el de la canción completa (con artista, como en la F5).
- **Ejemplo:** para *Corazones Rojos* (rock) → *La Llorona* (0,0468), *Labios Rotos* (0,0442), *Come, Come, Come* (0,0440), las tres de rock.
- **Dónde queda:** en memoria, en `SearchResult.related` (mismo formato que en la F5).

## Comandos por tramo
| Tramo | Comando |
|---|---|
| 1. Términos de las canciones | `python -m app.cli preprocess --all` |
| 2. Índices | `python -m app.cli index` |
| 3. Ver los términos de un texto | `python -m app.cli nlp-steps "<texto>"` |
| 4–5. Buscar (con o sin género) | `python -m app.cli search "<consulta>" [--genre rock\|hiphop\|electronic]` |
| Medir | `pytest -m corpus` · `python -m app.cli corpus-eval` · `python -m app.cli experiment experiments/configs/benchmark-{jamendo,msd}.yaml` |
