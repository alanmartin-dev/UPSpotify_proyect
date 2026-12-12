# F8 · Vectores por estrofa (`model=embed`)

## Problema

Con un solo vector por canción (título + artista + letra entera, ~356 palabras de media), un verso de 6 palabras se pierde. El vector de la canción resume toda la letra, y un verso pesa poco en él. Resultado: al buscar un verso, la canción correcta salía primera solo el 25 % de las veces.

## Qué se probó

Experimento `embed-fragmentos`: 300 versos + 300 títulos (`query_for`, seed 42), 2100 canciones, Docker `upspotify-search:dev`, CPU. Evidencia: [estrofas-metrics.json](evidencia/estrofas-metrics.json), [estrofas-log.txt](evidencia/estrofas-log.txt).

**A. Cambiar la instrucción de Qwen3** (una regla del tipo "tomá en cuenta la letra") **no alcanza**:

| Instrucción | Verso R@1 | Verso MRR | Título R@1 |
|---|---|---|---|
| anterior ("title, artist, fragment of lyrics or description") | 0.247 | 0.300 | 0.853 |
| "fragment of song lyrics" | 0.257 | 0.315 | 0.860 |
| sin instrucción | 0.190 | 0.243 | 0.493 |

**B. Un vector por estrofa.** Las estrofas se separan por línea en blanco, y las de más de 8 líneas se parten en bloques de 8: 21 956 fragmentos, 10,5 por canción. Resultados con la instrucción "fragment of song lyrics":

| Puntaje de la canción | Verso R@1 | Verso R@10 | Verso MRR | Título R@1 |
|---|---|---|---|---|
| canción entera (antes) | 0.257 | 0.420 | 0.315 | 0.860 |
| solo estrofas | 0.643 | 0.833 | 0.709 | 0.483 |
| **máx(canción, mejor estrofa)** (elegido) | **0.640** | **0.827** | **0.704** | **0.820** |

"Solo estrofas" no sirve para la búsqueda por título, porque el título no está en ninguna estrofa. El máximo conserva las dos cosas.

## Decisión

- `score(canción) = máx(coseno(q, canción), máx_j coseno(q, estrofa_j))`, en `EmbeddingRetriever.scores`.
- La instrucción de consulta pasa a "Given a fragment of song lyrics, retrieve the song whose lyrics contain this fragment".
- La recomendación canción–canción sigue usando el vector de la canción entera: no cambia.

## Dónde queda cada cosa

| Qué | Dónde |
|---|---|
| Corte en estrofas | `app/embeddings/index.py` → `chunks_of` |
| Máximo canción/estrofas | `app/embeddings/index.py` → `EmbeddingIndex(chunks, chunk_song_ids)`, `EmbeddingRetriever.scores` |
| Vectores de estrofa | tabla `song_chunk_embeddings` (song_id, model_name, chunk_no, embedding, content_hash) |
| Cálculo incremental | `app.cli embed`: recalcula si cambió el `content_hash` o si faltan las estrofas |
| Para otras PCs | `data/embeddings/qwen3.npz`, que ahora incluye `chunk_vectors` + `chunk_hash` (39,4 MB, antes 4 MB); se carga con `app.cli embed-import` |

## Costos

- Codificar las estrofas: 78 min en CPU, una sola vez. Los vectores de la BD se cargaron desde el experimento, verificando que cada canción tuviera exactamente sus `chunks_of`.
- Memoria: 21 956 × 1024 (90 MB en float32).
- Consulta: +4,3 ms.

## Cómo se probó

- **TDD**, rojo → verde: `tests/test_embeddings.py` (corte en estrofas, máx canción/estrofas, canciones sin estrofas) y `tests/test_embedding_store.py` (guardar, reemplazar, completar estrofas faltantes, exportar e importar). Suite completa: 273 verdes ([estrofas-pytest.txt](evidencia/estrofas-pytest.txt)).
- **Ruta real** (`make_embed_search_service`, la que usa la API) con las mismas 300 + 300 consultas: verso R@1 0.640 / MRR 0.704, título R@1 0.820. Coincide con el experimento.
- **API**: `GET /api/search?q=yo te prefiero fuera de foco&model=embed` → 1.º *Persiana Americana* (0.698).

## Cómo probarlo tú

1. `docker compose run --rm search-service python -m app.cli embed-import --model qwen3` → `estrofas importadas=21956` en una BD sin estrofas (0 si ya estaban).
2. `docker compose restart api`, luego `curl -G localhost:8010/api/search --data-urlencode "q=yo te prefiero fuera de foco" -d model=embed` → *Persiana Americana* primera.

## Pendiente

- No se midió con consultas por descripción ("canción triste sobre…").
- Esta nota debe enlazarse desde el README de la F8 cuando se escriba.
