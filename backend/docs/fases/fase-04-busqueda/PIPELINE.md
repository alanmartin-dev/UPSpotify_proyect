# Pipeline — Fase 04: Búsqueda top 10 + fragmento

> De la consulta del usuario a las 10 canciones con su fragmento de letra. Bitácora: [README.md](README.md)

## Vista general
![pipeline-general](img/pipeline-general.svg)

<sub>Fuente editable: [`img/pipeline-general.mmd`](img/pipeline-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

**Ejemplo que se sigue:** la consulta del PDF, **"vivo por amarte"**.

## Pasos

### 1. Preprocesar la consulta → `Query`
- **Implementado en:** [`app/services/search_service.py`](../../../search-service/app/services/search_service.py) → `SearchService.search()`; [`app/nlp/preprocess.py`](../../../search-service/app/nlp/preprocess.py) → `query()`, `query_all()`
- Se generan dos listas de términos, ambas con los stemmers español e inglés:

  | Campo | Regla | "vivo por amarte" |
  |---|---|---|
  | `terms` | sin stopwords (fallback a todas si quedan vacías) | `['viv', 'vivo', 'amart']` |
  | `full_terms` | todas las palabras, igual que se indexa el título (F2) | `['viv', 'vivo', 'por', 'amart']` |
- `Query(text, terms, full_terms)` es lo que recibe cualquier retriever. `text` se guarda para los embeddings de la F8.

### 2. Puntuar las 2100 canciones
- **Implementado en:** [`app/retrieval/title_boost.py`](../../../search-service/app/retrieval/title_boost.py) → `TitleBoostedRetriever.scores()`
- `score = 0,9 · coseno(query.terms, canción completa) + 0,1 · coseno(query.full_terms, solo título)`
- Los dos cosenos salen de los índices TF-IDF de la F3: `models/tfidf.*` (canción completa) y `models/tfidf_title.*` (solo títulos, mismas filas y mismo orden). Sigue siendo un **modelo coseno vectorial**.
- **Por qué α = 0,9:** decisión del usuario tras medirlo en las 2100 canciones (ver README §2).

### 3. Top 10 (solo canciones relacionadas)
- **Implementado en:** `top_k()`
- Se descartan las canciones con **score 0**: no comparten **ninguna** palabra con la consulta. Luego se ordena por score descendente, con **empates por id ascendente** para que el resultado sea determinista, y se toman **hasta 10**.
- **Si no queda ninguna** → `SearchResult(no_match=True, results=[])` y el mensaje **"No se encontraron canciones relacionadas"**, sin consultar la BD.
- **Ejemplos reales:**

  | consulta | resultado |
  |---|---|
  | `"99"` | 6 canciones (las únicas que contienen "99"); antes se rellenaba con 4 de score 0 |
  | `"123"`, `"xyzqerty"` | No se encontraron canciones relacionadas |
- **Por qué el umbral es exactamente "> 0" y no otro número:** el coseno está en [0, 1] y 0 significa "ninguna palabra en común". Un umbral mayor no separa bien: "receta de pollo al horno" (0,167, coincidencia accidental por `horn`) supera a "vivo por amarte" (0,126).

### 4. Datos de las 10 canciones
- **Implementado en:** [`app/infra/repositories.py`](../../../search-service/app/infra/repositories.py) → `PostgresSongRepository.get_many()`: una consulta `SELECT … WHERE id IN (…)` a la tabla `songs`.
- Devuelve `SongRecord`: título, artista, álbum, género, año, duración, carátula, **previewUrl** (audio de 30 s), enlace, letra e idioma.

### 5. Fragmento de la letra (requisito R4 del PDF)
- **Implementado en:** [`app/retrieval/snippet.py`](../../../search-service/app/retrieval/snippet.py) → `SnippetExtractor.extract()`
- **Regla:**
  1. cada línea no vacía de la letra **original** se preprocesa con el pipeline de la F2 (idioma de la canción);
  2. se elige la línea con **más términos distintos** de la consulta (la primera, si hay empate);
  3. se devuelven **3 líneas** desde ella; si es la última, la anterior y ella;
  4. si ninguna línea coincide, las 3 primeras.
- **Ejemplo** ("Miedo" de Caifanes, consulta "vivo por amarte"):
  ```
  Déjame amarte en vida        ← contiene 'amart'
  Hasta que el cielo
  Se caiga por nosotros
  ```
- Al comparar sin tildes ni mayúsculas y con stemming, "CORAZON" encuentra la línea "Mi corazón está roto".

### 6. Resultado
- `SearchResult(query, terms, results=[RankedSong(song, score, snippet) × ≤ 10], model, took_ms, candidates, no_match)`.
- La F6 lo traducirá al JSON del contrato del front (`results`, `related`, `meta`).
- **Salida real** (`python -m app.cli search "vivo por amarte"`):
  ```
   1. [0.1264] Miedo — Caifanes (rock, es)
          │ Déjame amarte en vida
   2. [0.1263] Azul — Zoé (rock, es)
          │ Estoy hundiéndome en el hábito de amarte
   3. [0.1162] Solo Dame Otra Oportunidad — Los Enanitos Verdes (rock, es)
          │ Si amarte estuvo mal
  ```
  La canción "Vivo por amarte" no está en el corpus; el sistema devuelve las canciones más cercanas por "amarte".

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? |
|---|---|---|
| Índice de canción completa | `models/tfidf.{npz,json}` | ❌ (`models/`) |
| Índice de títulos | `models/tfidf_title.{npz,json}` | ❌ |
| Resultado de una búsqueda | en memoria (la F6 lo registrará en `search_log`) | — |

## Comandos
```bash
docker compose run --rm search-service python -m app.cli index            # construye los 2 índices
docker compose run --rm search-service python -m app.cli search "vivo por amarte"
docker compose run --rm search-service python -m app.cli search "numb" --k 5
```
