# Pipeline — Fase 05: Recomendaciones (3 por canción)

> Cómo se eligen las 3 recomendaciones de cada canción del top. Bitácora: [README.md](README.md)

Requisito 2 del PDF: *"Para cada una de las canciones devueltas se debe recomendar las tres canciones más similares (**diferentes a las anteriores 10**)."*

## Vista general
![pipeline-general](img/pipeline-general.svg)

<sub>Fuente editable: [`img/pipeline-general.mmd`](img/pipeline-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

**Ejemplo que se sigue:** la búsqueda **"De Música Ligera"** y las recomendaciones de su 1.er resultado.

## Pasos

### 1. Partir del top de la búsqueda (F4)
- `SearchService.search()` obtiene hasta 10 canciones con score > 0. Sus ids, **en orden**, son la entrada del recomendador.
- **Ejemplo:** el top 10 de "De Música Ligera" es: De Música Ligera, Music:Response, Vida De Perros, Music Reach, One More Time, **Un Beso y Una Flor**, **Mariposa Traicionera**, Human After All…, **Una Noche en Potrerillos**, En el Cementerio.

### 2. Similitud canción–canción = coseno TF-IDF
- **Implementado en:** [`app/retrieval/recommender.py`](../../../search-service/app/retrieval/recommender.py) → `TfidfRecommender.similar()`
- Es el mismo modelo vectorial de la F3: el vector **unitario** TF-IDF de la canción completa (título + artista + letra). El coseno con todas las demás es un único producto matriz-vector disperso, `M · M[c]ᵀ`.
- No se usa el canal de título de la F4: recomendar es comparar **contenido** entre canciones.
- **Ejemplo:** vecinos más cercanos de *De Música Ligera* en todo el corpus:
  ```
  1,0000  De Música Ligera — Soda Stereo                    ← es ella misma
  0,1196  Un Beso y Una Flor — Vico C & Seguridad Social    ← está en el top 10: se excluye
  0,1168  Una Noche en Potrerillos — Los Enanitos Verdes     ← está en el top 10: se excluye
  0,0994  La Voz — Canserbero                               ✔ recomendada
  0,0969  Mariposa Traicionera — Maná                       ← está en el top 10: se excluye
  0,0937  Coral — Soda Stereo                               ✔ recomendada
  ```

### 3. Elegir 3 (regla voraz, en el orden del top)
- **Implementado en:** `TfidfRecommender.recommend()`
```
usadas ← ids del top
para cada canción c del top (1.º, 2.º, …):
    ordenar las 2100 por coseno(c, x) ↓, empate por id ↑
    recs[c] ← las 3 primeras con coseno > 0, x ≠ c y x ∉ usadas
    usadas ← usadas ∪ recs[c]
```
- **x ∉ top** → "diferentes a las anteriores 10" (PDF).
- **x ∉ recomendaciones ya dadas** → no se repiten entre grupos (recomendación del contrato del front).
- **coseno > 0** → nunca se recomienda algo sin ninguna palabra en común (misma regla que la F4).
- El 1.º resultado elige primero, porque es el más relevante para la consulta.

### 4. Por qué se parecen (ejemplo real)
- El coseno es la suma, término a término, de `peso_a × peso_b` sobre los términos que comparten:

  | Recomendación | coseno | términos en común | los que más aportan |
  |---|---|---|---|
  | La Voz — Canserbero | 0,0994 | 9 | `liger` 0,0233 · `aquel` 0,0161 · `ros` 0,0129 · `atras` 0,0118 · `algun` 0,0088 |
  | Coral — Soda Stereo | 0,0937 | 6 | `despert` 0,0207 · `stere` 0,0181 · `sod` 0,0179 · `piens` 0,0155 · `secret` 0,0136 |
  | Paramar — Los Prisioneros | 0,0933 | 6 | `evit` 0,0306 · `son` 0,0153 · `algun` 0,0149 · `amor` 0,0146 · `pens` 0,0119 |
- "Coral" sale en parte por compartir **artista** (`sod`, `stere`): el artista forma parte del texto de cada canción (F2).

### 5. Una sola lectura a la base y resultado
- `SearchService` pide a `PostgresSongRepository` las ≤ 10 canciones del top **y** las ≤ 30 recomendadas en **una sola consulta**.
- `SearchResult.related = { id_del_top: [RelatedSong(canción, coseno) × ≤ 3] }`. Es el mismo formato que `related` del contrato del front.
- Con `no_match` (F4) no hay recomendaciones: `related = {}`.

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? |
|---|---|---|
| Vectores para el coseno canción–canción | `models/tfidf.{npz,json}` (el mismo índice de la F3; **sin artefacto nuevo**) | ❌ |
| Recomendaciones de una búsqueda | en memoria, en `SearchResult.related` (la F6 las convierte a JSON) | — |

## Comandos
```bash
docker compose run --rm search-service python -m app.cli search "De Música Ligera"
# → bajo cada resultado: "↳ recomendada [coseno] título — artista (género)"
```
