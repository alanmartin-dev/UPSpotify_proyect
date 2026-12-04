# Pipeline — Fase 03: Modelo vectorial TF-IDF

> Cómo los términos de cada canción se convierten en un vector y cómo se compara una consulta. Bitácora: [README.md](README.md)

Fórmulas de `scriptexamen.py` (versión "Sin pandas": `bagWords`, `weight_tf`, `document_frecuency`, `inverse_document_frecuency`, `tf_idf`, `vectores_unitarios`, `coseno_vectorial`), vectorizadas con `scipy.sparse`.

## Vista general
![pipeline-general](img/pipeline-general.svg)

<sub>Fuente editable: [`img/pipeline-general.mmd`](img/pipeline-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

**Ejemplo que se sigue:** *Numb* — Linkin Park (114 términos, 49 distintos, N = 2100).

## Pasos

### 1. Entrada: términos de cada canción
- **De dónde:** `songs.clean_text` (F2), leído en orden de `id`. Solo se indexan canciones ya preprocesadas.
- **Implementado en:** [`app/retrieval/build_index.py`](../../../search-service/app/retrieval/build_index.py) → `build_index()`
- **Ejemplo:** `numb linkin park tire want feel faithless lost surfac know expect put …`

### 2. Matriz tf (bolsa de palabras)
- `tf[d, t]` = veces que aparece el término `t` en la canción `d`. Es la matriz BoW del script, pero con **filas = canciones** y **columnas = términos**, guardada **dispersa** (CSR): de 2100 × 21 018 = 44 millones de celdas, solo 190 700 son distintas de 0 (**0,43 %**).
- El vocabulario está **ordenado alfabéticamente**, así que la columna de cada término es estable y reproducible.

### 3. wtf = 1 + log10(tf)
- Suaviza la repetición: un término que aparece 8 veces no pesa 8 veces más.
- **Ejemplo:** `undertow` aparece 8 veces en *Numb* → wtf = 1 + log10(8) = **1,9031**.

### 4. df e idf = log10(N / df)
- `df[t]` = número de canciones donde aparece `t`; `idf` premia los términos raros y castiga los comunes.
- No hay división por cero: el vocabulario sale del propio corpus, así que df ≥ 1. El script original sí podía dividir por cero.
- **Ejemplos reales:**

  | término | df | idf |
  |---|---|---|
  | `know` | 982 | 0,33 |
  | `yeah` | 677 | 0,49 |
  | `oh` | 654 | 0,51 |
  | `amor` | 129 | 1,21 |
  | `numb` | 17 | 2,09 |
  | `undertow` | 2 | 3,02 |

  Las interjecciones ("oh", "yeah") quedan con idf bajo, como se previó en la F2.

### 5. Peso w = wtf · idf
- **Ejemplo** (*Numb*, los 10 términos de más peso):

  | término | tf | wtf | df | idf | w = wtf·idf | unitario |
  |---|---|---|---|---|---|---|
  | undertow | 8 | 1,9031 | 2 | 3,0212 | 5,7496 | 0,4197 |
  | awar | 3 | 1,4771 | 6 | 2,5441 | 3,7579 | 0,2743 |
  | numb | 6 | 1,7782 | 17 | 2,0918 | 3,7195 | 0,2715 |
  | becom | 11 | 2,0414 | 57 | 1,5663 | 3,1975 | 0,2334 |
  | tightli | 1 | 1,0000 | 2 | 3,0212 | 3,0212 | 0,2205 |
  | smother | 1 | 1,0000 | 4 | 2,7202 | 2,7202 | 0,1985 |
  | tire | 6 | 1,7782 | 73 | 1,4589 | 2,5941 | 0,1893 |
  | faithless | 1 | 1,0000 | 6 | 2,5441 | 2,5441 | 0,1857 |
  | caught | 8 | 1,9031 | 102 | 1,3136 | 2,4999 | 0,1825 |
  | disappoint | 1 | 1,0000 | 7 | 2,4771 | 2,4771 | 0,1808 |

### 6. Vector unitario
- `d̂ = w / ‖w‖₂`. Para *Numb*, ‖w‖₂ = 13,7006, así que cada peso se divide por 13,7006 y el vector queda con norma 1.
- Una canción sin pesos queda como vector 0, igual que el `norma = 1` del script.
- Con vectores unitarios, **coseno = producto punto**.

### 7. Artefacto (npz + JSON)
- **Implementado en:** [`app/retrieval/tfidf.py`](../../../search-service/app/retrieval/tfidf.py) → `TfidfIndex.save()` / `load()`
- `models/tfidf.npz`: matriz unitaria comprimida (1,5 MB).
- `models/tfidf.json`: `terms` (columna → término), `idf`, `df`, `song_ids` (fila → id de la BD), `meta` (n_docs, n_terms, fórmula, `corpus_sha256` del `clean_text` usado y `created_at`). Es legible: se puede abrir para ver el idf de cualquier término.
- **Por qué no joblib:** medido con N=5, **npz+JSON carga en 23 ms y joblib en 46 ms**; además ocupa 2,2 MB frente a 3,0 MB. Cargar un `.joblib` puede ejecutar código (pickle) y depende de las versiones de las librerías.

### 8. Consulta → coseno (lo usa la F4)
- **Implementado en:** `TfidfIndex.query_vector()` y `scores()`
- Los términos de la consulta (F2, `query()`) se pesan con **la misma fórmula y el mismo idf del índice**. Los términos que no están en el vocabulario se ignoran. Luego se normaliza y se multiplica por la matriz: **un producto matriz-vector da los 2100 cosenos** (0,5 ms).
- Resultado: 2100 scores en [0, 1], en el orden de `song_ids`.
- **Ejemplos reales:**
  ```
  'numb'                               → PROGRESSO — Alesso 0,498 · Numb — LINKIN PARK 0,272 · High on Life — Martin Garrix 0,219
  'tired of being what you want me to be' → The Tired and the Hurt — Moby 0,184 · Tired — Alan Walker 0,150 · Numb — LINKIN PARK 0,145
  'linkin park'                        → 3 canciones de LINKIN PARK (0,235 · 0,216 · 0,204)
  ```
  En la primera consulta, *PROGRESSO* gana a *Numb* porque su letra corta repite "numb", así que el término pesa más en su vector. Es el comportamiento correcto de TF-IDF; si se da más peso al título es una decisión de la F4.

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? | Cómo se regenera |
|---|---|---|---|
| Matriz unitaria canciones × términos | `models/tfidf.npz` | ❌ (`models/` ignorado) | `python -m app.cli index` (~0,3 s) |
| Vocabulario, idf, df, ids, metadatos | `models/tfidf.json` | ❌ | ídem |
| Gráficos del idf | `docs/fases/fase-03-tfidf/img/tfidf-idf-*.png` | ❌ (docs local) | `python -m app.cli tfidf-report --out …` |

## Comandos
```bash
docker compose run --rm search-service python -m app.cli index
docker compose run --rm search-service python -m app.cli tfidf-explain amor oh numb --top 3
docker compose run --rm search-service python -m app.cli tfidf-report --out /workspace/tmp-idf
```
