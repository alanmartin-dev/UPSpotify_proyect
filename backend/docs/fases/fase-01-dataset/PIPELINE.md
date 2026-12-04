# Pipeline — Fase 01: Dataset (APIs → corpus → base de datos)

> Cómo se obtienen, filtran y guardan las canciones. Bitácora (pruebas, tiempos, capturas): [README.md](README.md)

**No es web scraping.** No se descarga ni se parsea HTML. Se llaman dos **APIs públicas que devuelven JSON**:
- **iTunes Search API** (Apple) → metadatos, carátula y audio de 30 s.
- **LRCLIB** → letras.

Ninguna necesita clave.

## Vista general

![pipeline-general](img/pipeline-general.svg)

<sub>Fuente editable: [`img/pipeline-general.mmd`](img/pipeline-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


![pipeline-secuencia-http](img/pipeline-secuencia-http.svg)

<sub>Fuente editable: [`img/pipeline-secuencia-http.mmd`](img/pipeline-secuencia-http.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


**Ejemplo que se sigue en todo el documento:** *Numb* — Linkin Park.

---

## Pasos

### 0. Entrada: la lista de artistas semilla
- **Archivo:** [`data/seeds.yaml`](../../../data/seeds.yaml) (versionado en git).
- **"Semilla" tiene dos sentidos:**
  - **Artistas semilla:** el punto de partida de la búsqueda. Son 70 artistas repartidos en `rock`, `electronic` y `hiphop`. El género de cada canción es el de la lista en la que está su artista.
  - **`seed: 42`:** la semilla aleatoria. Fija el barajado y el muestreo, así que el resultado es el mismo en cada corrida. Probado: 5/5 CSV idénticos.
- **Parámetros:** `per_genre: 700`, `max_per_artist: 40`, `min_words: 50`.
- **Ejemplo:** `rock: [Linkin Park, Foo Fighters, …]`.

### 1. Llamada a iTunes Search API
- **Implementado en:** [`app/ingest/itunes.py`](../../../search-service/app/ingest/itunes.py) → `ItunesSource.tracks_by_artist()`, sobre [`app/ingest/http_cache.py`](../../../search-service/app/ingest/http_cache.py) → `CachedHttp.get_json()`.
- **Petición** (1 por artista):
  ```
  GET https://itunes.apple.com/search?term=Linkin Park&entity=song&attribute=artistTerm&limit=200&country=US
  ```
  `attribute=artistTerm` busca por nombre de artista; `limit=200` es el máximo que permite la API.
- **Respuesta real** (1 de los 200 resultados, recortada):
  ```json
  {
    "kind": "song",
    "trackId": 528437514,
    "artistName": "LINKIN PARK",
    "trackName": "Numb",
    "collectionName": "Meteora",
    "primaryGenreName": "Hard Rock",
    "releaseDate": "2003-03-25T08:00:00Z",
    "trackTimeMillis": 187508,
    "previewUrl": "https://audio-ssl.itunes.apple.com/itunes-assets/AudioPreview211/…/mzaf_3013383482601094146.plus.aac.p.m4a",
    "artworkUrl100": "https://is1-ssl.mzstatic.com/image/thumb/…/100x100bb.jpg",
    "trackViewUrl": "https://music.apple.com/us/album/numb/528435845?i=528437514&uo=4"
  }
  ```
- **Salida** → `TrackMeta` ([`app/domain/models.py`](../../../search-service/app/domain/models.py)):

  | Campo iTunes | → `TrackMeta` | Transformación |
  |---|---|---|
  | `trackId` | `external_id` | a texto |
  | `trackName` | `title` | — |
  | `artistName` | `artist` | — |
  | `collectionName` | `album` | — |
  | `primaryGenreName` | `source_genre` | — |
  | `releaseDate` | `year` | primeros 4 caracteres → int (o `None` si viene `null`) |
  | `trackTimeMillis` | `duration_ms` | — |
  | `artworkUrl100` | `cover_url` | `100x100bb` → `600x600bb` (carátula grande) |
  | `previewUrl` | `preview_url` | audio de 30 s (enlace estable, sin caducidad) |
  | `trackViewUrl` | `external_url` | — |
- **Reglas de red:**
  - Pausa de **3,2 s** entre llamadas, porque iTunes admite unas 20 por minuto.
  - Hasta 4 reintentos ante errores 403/429/5xx.
  - **Caché:** cada respuesta se guarda en `data/raw/itunes/<hash de la URL>.json`. La siguiente corrida no toca la red.
- **Respuestas degradadas (caso Paramore):** si una respuesta trae canciones pero **ninguna** con `previewUrl`, se considera degradada. No se guarda en caché y se reintenta con el término en minúsculas (`term=paramore`), que es una URL equivalente. Motivo: la CDN de Apple servía una respuesta vieja para la URL exacta `term=Paramore&limit=200` (0/199 previews), mientras que `term=paramore` devolvía 193/193.

### 2. Filtros sobre las canciones de iTunes
- **Implementado en:** [`app/ingest/cleaning.py`](../../../search-service/app/ingest/cleaning.py) y [`app/ingest/build_dataset.py`](../../../search-service/app/ingest/build_dataset.py) → `_songs_for_artist()`.
- **Embudo real de Linkin Park:** 200 resultados →

  | Filtro | Regla | Descartadas | Ejemplo real descartado |
  |---|---|---|---|
  | otro artista | el artista semilla debe estar contenido en `artistName` (sin tildes ni mayúsculas) — `matches_artist()` | 2 | "Mistah Nerf — Linkin Park - Bleed It Out (NerF 2012 Remix)" |
  | variante | entre paréntesis/corchetes o tras " - ": live, remix, mix, dub, VIP, extended, demo, acoustic, instrumental, karaoke, acapella, edit, gira, unplugged, version… (pero **no** "Album/Single/Original Version" ni "Remastered") — `is_variant()` | 8 | "What I've Done (Live)" |
  | género distinto | `primaryGenreName` debe pertenecer a la familia del artista (rock ⊇ Rock, Hard Rock, Alternative, Metal, Punk…) — `genre_family()` | 4 | "New Divide" (Soundtrack) |
  | sin preview | `previewUrl` vacío | 0 | — |
  | duplicado | mismo título normalizado (sin paréntesis, minúsculas, sin tildes) → se queda el de **año más antiguo**; si empatan, el de `external_id` menor como texto — `dedupe()` | 79 | "In the End" aparece en *Hybrid Theory*, *Deluxe Edition* y *20th Anniversary* |
  | **quedan** | | **107 candidatas únicas** | |

### 3. Orden aleatorio reproducible
- `random.Random(f"42:Linkin Park").shuffle(candidatas)`: cada artista tiene su propia semilla derivada de la global. Así se elige un subconjunto variado (no solo los éxitos) y siempre el mismo.

### 4. Llamada a LRCLIB (letra)
- **Implementado en:** [`app/ingest/lrclib.py`](../../../search-service/app/ingest/lrclib.py) → `LrclibSource.lyrics_for()`.
- **Petición** (1 por canción candidata, hasta tener 40 válidas por artista):
  ```
  GET https://lrclib.net/api/get?artist_name=LINKIN PARK&track_name=Numb&album_name=Meteora&duration=188
  ```
  Se envía la **duración** para que LRCLIB devuelva la letra de *esa* grabación (tolera ±2 s).
- **Respuesta real** (recortada):
  ```json
  {
    "id": 14348,
    "trackName": "Numb",
    "artistName": "LINKIN PARK",
    "albumName": "Meteora",
    "duration": 186.0,
    "instrumental": false,
    "plainLyrics": "I'm tired of being what you want me to be\nFeeling so faithless, lost under the surface\n…",
    "syncedLyrics": "[00:21.58]I'm tired of being what you wa…"
  }
  ```
  Se usa **`plainLyrics`** (texto limpio). `syncedLyrics` trae marcas de tiempo y no se usa.
- Pausa de 0,25 s entre llamadas; caché en `data/raw/lrclib/`. Un 404 (no hay letra) también se guarda en caché.

### 5. Criterios para aceptar una letra
| Criterio | Motivo | Descartadas (corpus completo) |
|---|---|---|
| LRCLIB la tiene (`plainLyrics` no vacío) | sin letra no hay texto que indexar | 495 |
| `instrumental == false` | las instrumentales no tienen letra | incluidas arriba |
| **≥ 50 palabras** | una letra muy corta da poca señal a TF-IDF | 56 |

*Numb* tiene 295 palabras → ✅. Se aceptan canciones hasta llegar a **40 por artista**; las que sobran no se piden (2126 no fueron necesarias).

### 6. Idioma
- **Implementado en:** `build_dataset.py` → `detect_language()`.
- `langdetect` cargado **solo con los perfiles `en` y `es`**, con seed 0 para que sea reproducible. Las letras repetitivas ("Steam machine" ×10) ya no se clasifican como checo o galés.
- *Numb* → `en`. Este valor elige el stemmer en la F2.

### 7. Balance y escritura del corpus
- Cada género junta su *pool*: rock 907, electrónica 841, hip hop 824. Se muestrean **700 por género** con `seed 42` (`balanced_sample()`).
- **Salida:** [`data/canciones.csv`](../../../data/canciones.csv), el **corpus**: 2100 filas ordenadas por (género, artista, título), UTF-8. Cada fila es un **documento** del modelo vectorial.
- **Columnas:** `source, external_id, title, artist, album, genre, source_genre, year, duration_ms, cover_url, preview_url, external_url, lyrics, lyrics_source, language, seed_artist`.
- **Fila real de *Numb*** (letra recortada):
  ```
  itunes,1668485735,Numb,LINKIN PARK,Meteora,rock,Alternative,2003,187508,https://…600x600bb.jpg,https://audio-ssl…m4a,https://music.apple.com/…,"I'm tired of being what you want me to be…",lrclib,en,Linkin Park
  ```
  iTunes publica *Numb* de *Meteora* dos veces (`trackId` 528437514 "Hard Rock" y 1668485735 "Alternative", mismo año y duración). El desempate del paso 2 se quedó con 1668485735; es la misma canción.
- [`data/stats.json`](../../../data/stats.json): conteos por género, idioma y artista, longitud de letras y descartes por motivo.

### 8. Corpus → base de datos (tabla `songs`)
- **Implementado en:** [`app/ingest/load_songs.py`](../../../search-service/app/ingest/load_songs.py) → `load_songs()`, con la clase `Song` de [`app/infra/orm.py`](../../../search-service/app/infra/orm.py).
- **Comando:** `python -m app.cli load-songs`.
- **Mapeo CSV → columnas de `songs`:**

  | CSV | `songs` | Transformación |
  |---|---|---|
  | `source`, `external_id` | `source`, `external_id` | clave única `(source, external_id)` |
  | `title`, `artist`, `album`, `genre`, `source_genre`, `cover_url`, `preview_url`, `external_url`, `lyrics`, `lyrics_source`, `language` | mismas | texto vacío → `NULL` |
  | `year`, `duration_ms` | `year`, `duration_ms` | texto → `int` (vacío → `NULL`) |
  | — | `content_hash` | `sha256(title ␟ artist ␟ lyrics)` |
  | — | `clean_text` | `NULL`: lo llena la **F2** (preprocesamiento) |
  | — | `id`, `created_at`, `updated_at` | los pone Postgres |
  | `seed_artist` | — | solo para estadísticas; no se guarda en la BD |

- **Sincronización** (la BD es un **espejo** del CSV, en una sola transacción):

  | Situación | Acción | Corrida real |
  |---|---|---|
  | canción nueva | `INSERT` | 1.ª vez: **2100** |
  | misma canción, mismo `content_hash` | no se toca (idempotente) | 2.ª vez: **2100 sin cambios** |
  | cambió título/artista/letra | `UPDATE` + `clean_text = NULL` (la F2 la reprocesa) | — |
  | ya no está en el CSV | `DELETE` | — |
- **Fila real en Postgres:**
  ```
   id   | external_id | title | artist      | genre | language | year | duration_ms | hash         | letra
   1634 | 1668485735  | Numb  | LINKIN PARK | rock  | en       | 2003 | 187508      | 448e5ced06e2 | I'm tired of being what you want me to be / …
  ```

---

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? | Cómo se regenera |
|---|---|---|---|
| Lista de artistas + parámetros | `data/seeds.yaml` | ✅ | se edita a mano |
| Respuestas crudas de iTunes y LRCLIB | `data/raw/itunes/*.json`, `data/raw/lrclib/*.json` (85 MB, 3300+ archivos) | ❌ (caché) | `build-dataset` (26 min con red) |
| **Corpus** (2100 documentos) | `data/canciones.csv` (4,7 MB) | ✅ (uso académico) | `build-dataset` (7 s con caché) |
| Estadísticas | `data/stats.json` | ✅ | `build-dataset` |
| Canciones en la BD | Postgres `upspotify` → tabla `songs` | ❌ (volumen Docker `pgdata`) | `load-songs` (0,2 s) |
| `clean_text` | columna de `songs` | ❌ | **F2** |

## Comandos
Desde `backend/`:
```bash
# 1–7. APIs → corpus (usa la caché data/raw/ si existe)
docker compose run --rm search-service python -m app.cli build-dataset
# 1–7 + comprobación de reproducibilidad (N reconstrucciones, mismo sha256)
docker compose run --rm search-service python -m app.cli build-dataset --repeat 5
# auditoría del corpus (invariantes + previews reales)
docker compose run --rm search-service python -m app.cli dataset-audit
# 8. corpus → tabla songs
docker compose up -d postgres
docker compose run --rm search-service python -m app.cli load-songs
# ver la tabla
docker compose exec postgres psql -U upspotify -d upspotify -c "SELECT genre, language, count(*) FROM songs GROUP BY 1,2"
```
