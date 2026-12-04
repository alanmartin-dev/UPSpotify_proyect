# Fase 01 — Dataset

> Flujo de datos completo (APIs → corpus → BD, con el ejemplo real de *Numb*): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-03 · Rama: `backend` · Commit: `d6d32e9`

## 1. Qué se hizo
- **Objetivo:** dataset propio de canciones con letra, extraído de APIs, balanceado en rock / electrónica / hip hop.
- **Requisito del PDF que cubre:** **R3** — "Cada grupo debe crear su propio dataset de canciones. Se recomienda extraer las letras de canciones de una base de datos mediante una API". También prepara **R4**: `previewUrl` para el fragmento de audio y la letra para el fragmento de texto.
- **Resultado:** `data/canciones.csv` con **2100 canciones** (700 por género), 70 artistas semilla, 1672 en inglés y 428 en español, todas con letra (≥ 50 palabras), audio de 30 s y carátula. Archivo de 4,7 MB. **Cargado en Postgres:** tabla `songs` con 2100 filas (`load-songs`).

| Archivo | Para qué |
|---|---|
| `data/seeds.yaml` | configuración: seed, tamaños, lista de artistas por género (con los descartes anotados) |
| `app/domain/models.py`, `ports.py` | `TrackMeta`, `Lyrics`; puertos `MusicSource`, `LyricsSource` |
| `app/ingest/http_cache.py` | GET con caché en disco (`data/raw/`), pausa entre llamadas, reintentos y validación (no guarda respuestas degradadas) |
| `app/ingest/itunes.py` | fuente musical (iTunes Search API); si la respuesta llega degradada, reintenta con una URL equivalente |
| `app/ingest/lrclib.py` | fuente de letras (LRCLIB) |
| `app/ingest/cleaning.py` | reglas puras: familia de género, variantes, duplicados, balance |
| `app/ingest/build_dataset.py` | orquestador + detección de idioma |
| `app/ingest/audit.py` | invariantes del CSV final + comprobación de previews en red |
| `app/ingest/dataset_report.py` | gráficos descriptivos |
| `app/ingest/load_songs.py` | corpus → tabla `songs` (espejo del CSV: insert/update/delete, `content_hash`) |
| `app/cli.py` | `build-dataset [--repeat N]`, `dataset-audit`, `dataset-report`, `load-songs` |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| iTunes Search API para metadatos | Spotify, Deezer | `previewUrl` estable y sin clave. Spotify ya no da previews a apps nuevas y Deezer firma sus URLs con caducidad (`hdnea=exp=…`, **verificado**) |
| LRCLIB `plainLyrics` | Genius | sin clave; búsqueda por artista + título + álbum + duración |
| Géneros por **familia** (`Hard Rock`, `Alternative` → rock; `Dance`, `House` → electrónica; `Hip-Hop/Rap`, `Latin Rap` → hip hop) | exigir `primaryGenreName == "Rock"` | iTunes etiqueta a Linkin Park como "Hard Rock"/"Alternative" |
| Descartar variantes (live, remix, dub, VIP, acapella, versión acústica, gira…) | conservarlas | repiten la letra de la original y sesgan la similitud |
| Duplicados: mismo título normalizado dentro del artista semilla → la versión más antigua | comparar el `artistName` de iTunes | iTunes escribe la misma colaboración de formas distintas ("Alan Walker" vs "Alan Walker, Au/Ra & Tomine Harket") |
| Descartar canciones sin `previewUrl` | dejarlas con `previewUrl = null` | todas suenan en el reproductor del front |
| Respuesta de iTunes sin **ningún** `previewUrl` = degradada: no se guarda en caché y se reintenta con el término en minúsculas | confiar en la caché / reintentar la misma URL | **caso Paramore (ver §7)**: la CDN de Apple sirve una respuesta vieja para la URL exacta `term=Paramore&limit=200` (0/199 previews); `term=paramore` devuelve 193/193 |
| Idioma: `langdetect` **solo con perfiles es/en** y seed 0 | `langdetect` completo | con todos los idiomas, 30 letras repetitivas salían como checo, galés, somalí… ("Steam machine" ×10). El corpus es bilingüe por construcción |
| Máx. 40 canciones por artista + 700 por género con muestreo `seed=42` | sin topes | diversidad de artistas y balance entre géneros |
| Caché cruda en `data/raw/` (fuera de git) | volver a pedir cada vez | idempotente: la 2.ª corrida no toca la red y el resultado es reproducible aunque las APIs cambien |
| `year` opcional, `duration_ms` obligatorio | ambos obligatorios | igual que `types.ts` del front (`year?: number`, `durationMs: number`) |
| BD = espejo del CSV (borra lo que ya no está), comparando `content_hash` | solo insertar | el CSV es la fuente de verdad; si cambia una letra, `clean_text` se pone a NULL para que la F2 la reprocese (idempotente, como en Jobia) |
| Piloto con 6 artistas antes de la corrida completa | lanzar directo los 70 | midió el rendimiento de cada filtro y destapó los primeros bugs en 2 min en vez de 26. Ya se eliminó; lo aprendido está en la tabla de §4 |

## 3. Diagrama / pseudocódigo
![flujo-dataset](img/flujo-dataset.svg)

<sub>Fuente editable: [`img/flujo-dataset.mmd`](img/flujo-dataset.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


**Embudo de descartes** (corrida final, `data/stats.json`):
| Motivo | Canciones |
|---|---|
| variante (live/remix/…) | 2047 |
| duplicado | 1973 |
| género distinto | 1343 |
| sin letra en LRCLIB | 495 |
| sin `previewUrl` | 0 |
| letra < 50 palabras | 56 |
| sobran (tope de 40 por artista) | 2126 |
| **pool antes de balancear** | rock 867 · electrónica 841 · hip hop 824 |
| **dataset final** | **700 · 700 · 700** |

## 4. Cómo se probó

**Tests (TDD): rojo → verde.** Rojo inicial: `ModuleNotFoundError` en los 3 módulos nuevos ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)). Verde final: **86/86** ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)).

Cada bug encontrado con datos reales se escribió primero como test que fallaba:
| Bug detectado | Cómo se detectó | Test rojo → verde |
|---|---|---|
| "(Nero Dub)", "(Ibiza Version)", "(Gira 2007)" no se filtraban | revisión del piloto | `test_is_variant_detects_non_original_versions[...]` (7 casos) |
| colaboraciones contaban como artistas distintos en las estadísticas | revisión del piloto | `test_build_dataset_writes_clean_...` (`seed_artist`) |
| 30 letras clasificadas como checo, galés, somalí… | revisión de la corrida 1 | `test_detect_language_chooses_between_spanish_and_english` (6 casos) |
| "Darkside" duplicada por cómo iTunes escribe la colaboración | `dataset-audit` | `test_dedupe_ignores_how_itunes_spells_the_collaboration` |
| "Who I Am (Acapella)" | `dataset-audit` | `test_is_variant_...[Who I Am (Acapella)]` |
| 30 canciones de Paramore sin `previewUrl` | `dataset-audit` | `test_build_dataset_...` (`no_preview`) |
| Carga en BD (`load_songs`): inserción, idempotencia, actualización por hash, borrado | TDD (rojo: [`evidencia/pytest-rojo-load-songs.txt`](evidencia/pytest-rojo-load-songs.txt)) | `tests/test_load_songs.py` (4 tests de integración contra `upspotify_test`) |
| Paramore **sí** tiene previews (lo detectó el usuario): la caché había congelado una respuesta degradada de la CDN de Apple | revisión del usuario + `curl` comparando URLs (`evidencia/paramore-cdn.txt`) | `test_cached_http_does_not_persist_invalid_responses_and_refreshes_them`, `test_itunes_refetches_a_cached_response_where_no_song_has_a_preview`, `test_itunes_retries_with_an_equivalent_url_when_the_response_is_degraded`, `test_itunes_does_not_retry_healthy_responses` |

Nota de honestidad: el test de `dataset_report` (gráficos) se escribió junto con su implementación, no antes. Su rojo solo muestra que faltaba `matplotlib`.

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | `42` (barajado por artista y balance) · `langdetect` seed `0` |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) |
| Repeticiones (N) | 5 reconstrucciones desde caché |
| Resultado | **5/5 CSV idénticos byte a byte** (sha256 `c72a5c8d0f3611be…`) |
| Comando | `python -m app.cli build-dataset --repeat 5` |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | httpx 0.29.0 · langdetect 1.0.9 · PyYAML 6.0.4 · matplotlib 3.11.2 |

**Tiempos** ([`evidencia/timings.csv`](evidencia/timings.csv))
| Operación | Media | Desv. | N | Llamadas de red |
|---|---|---|---|---|
| Corrida 1 con red (72 artistas) | 1565,8 s (26 min) | — | 1 | iTunes 65 · LRCLIB 2597 |
| Corrida 2 (5 artistas nuevos) | 136,7 s | — | 1 | iTunes 5 · LRCLIB 270 |
| Corrida 3 (tras correcciones) | 81,0 s | — | 1 | iTunes 0 · LRCLIB 171 |
| Corrida 4 (Paramore recuperado) | 14,6 s | — | 1 | iTunes 2 · LRCLIB 9 |
| Reconstrucción desde caché | 6,81 s | 0,15 s | 5 | 0 |
| `load-songs` carga inicial (2100 filas, BD de test) | 210,7 ms | 7,8 ms | 5 | — |
| `load-songs` recarga sin cambios (2100) | 76,4 ms | 1,1 ms | 5 | — |

Las corridas con red no se repiten N veces: dependen de la red y de los límites de las APIs (iTunes ~20 peticiones/min). Lo que se mide N veces es la parte determinista.

**Auditoría del CSV final** ([`evidencia/auditoria.txt`](evidencia/auditoria.txt)): 10/10 invariantes OK y 10/10 `previewUrl` de una muestra (seed 42) responden `200 audio/x-m4p`.

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| Specs de la PC | ![](img/01-env.png) |
| TDD rojo | ![](img/02-pytest-rojo.png) |
| TDD rojo de la carga en BD | ![](img/02b-pytest-rojo-load-songs.png) |
| TDD verde 78/78 | ![](img/03-pytest-verde.png) |
| Reproducibilidad 5/5 | ![](img/04-reproducibilidad.png) |
| Auditoría | ![](img/05-auditoria.png) |
| Corrida 1 con red | ![](img/06-corrida1-red.png) |
| Corrida final | ![](img/07-corrida-final.png) |
| Paramore: URL exacta degradada en la CDN de Apple | ![](img/08-paramore-cdn.png) |
| Corpus → BD: `load-songs` 1.ª vez (2100 insertadas) y 2.ª vez (2100 sin cambios) | ![](img/09-load-songs.png) |
| Tabla `songs` en Postgres (por género/idioma y la fila de *Numb*) | ![](img/10-songs-en-bd.png) |
| Canciones por género e idioma | ![](img/dataset-genero-idioma.png) |
| Canciones por artista | ![](img/dataset-artistas.png) |
| Longitud de letras | ![](img/dataset-longitud-letras.png) |
| Año de lanzamiento | ![](img/dataset-anios.png) |

## 6. Cómo probarlo tú
Desde `backend/`, con Postgres levantado (`docker compose up -d postgres`):
```bash
# 1. Tests
docker compose run --rm search-service pytest -q
# → "86 passed"

# 2. Auditar el dataset (invariantes + 10 previews reales)
docker compose run --rm search-service python -m app.cli dataset-audit
# → 10 líneas [OK], "10/10 responden 200", "RESULTADO: OK"

# 3. Reproducibilidad: reconstruir 5 veces desde la caché
docker compose run --rm search-service python -m app.cli build-dataset --repeat 5
# → "llamadas de red: itunes=0 lrclib=0" y "5/5 idénticas"

# 4. Ver el dataset
head -c 600 data/canciones.csv; cat data/stats.json
# → columnas source,external_id,title,...,seed_artist · 2100 canciones, 700 por género

# 5. Cargar el corpus en la BD (dos veces: la 2.ª no debe cambiar nada)
docker compose run --rm search-service python -m app.cli load-songs
docker compose run --rm search-service python -m app.cli load-songs
# → 1.ª "inserted=2100", 2.ª "unchanged=2100"
docker compose exec postgres psql -U upspotify -d upspotify -c "SELECT genre, language, count(*) FROM songs GROUP BY 1,2"
# → electronic 684/16 · hiphop 539/161 · rock 449/251 (en/es)

# 6. (opcional) Regenerar gráficos
docker compose run --rm search-service python -m app.cli dataset-report --out /workspace/tmp-graficos
# → 4 PNG en backend/tmp-graficos/ (bórralos después)
```
Sin la caché (`data/raw/`, 85 MB, fuera de git), el paso 3 vuelve a descargar todo (~26 min) y el resultado puede variar si iTunes o LRCLIB cambiaron su catálogo. **El dataset de referencia es `data/canciones.csv`.**

## 7. Blast radius y pendientes
- **Corrección posterior (descubierta en el blast radius de la F3):** 4 canciones estaban duplicadas porque eran colaboraciones entre dos artistas semilla (p. ej. Martin Garrix & David Guetta), y cada artista tomó una edición distinta de iTunes. Se añadió una deduplicación global (`song_key` = título normalizado + letra, descarte `duplicate_other_seed`) y una invariante en `dataset-audit`. El dataset sigue en 2100 (700 por género), reproducible 5/5. Detalle: [F3 §7](../fase-03-tfidf/README.md).
- **Hecho del que depende que esto sea seguro:** el CSV que consumen F2–F8 cumple las invariantes que el resto del sistema asume: ids únicos, sin duplicados ni variantes, idioma ∈ {en, es} (el stemmer de F2 solo conoce esos dos), `previewUrl` y `durationMs` siempre presentes (contrato del front). **Probado ejecutándolo:** `dataset-audit` sobre las 2100 filas reales → 10/10 OK, más 10 previews reales con HTTP 200. La auditoría encontró 3 bugs que los tests unitarios no cubrían; ahora cada uno tiene su test.
- **Qué podría romper:**
  - Si iTunes o LRCLIB cambian, una descarga nueva sin caché da otro dataset. El CSV es la referencia y la caché `data/raw/` permite reconstruirlo idéntico.
  - Español: 20 % (428), concentrado en rock (251) y hip hop (161). Electrónica en español solo tiene 16 canciones (10 de Bomba Estéreo; el resto son temas en español de artistas anglo): iTunes etiqueta la electrónica latina como "Pop Latino". Afecta a las consultas en español de electrónica; es una limitación a mencionar en el informe.
  - Faithless (3), Bomba Estéreo (10) y Oasis (9) aportan poco: la búsqueda de iTunes por artista devuelve muchas canciones de otros artistas.
  - **Lección del caso Paramore:** una caché que guarda todo congela los fallos pasajeros de la API. Ahora `CachedHttp` acepta `valid=` y no guarda lo que no la pasa. Al principio se concluyó que era "una restricción del sello", sin verificarlo; el usuario lo desmintió y la verificación con `curl` mostró la causa real. ![](img/08-paramore-cdn.png)
- **Pendientes:**
  - **Decidido por el usuario:** `canciones.csv` **se versiona** (uso académico; el usuario asume que el repo es público). `data/seeds.yaml` se versiona (es la receta del dataset, sin copyright). Piloto eliminado.
  - `clean_text` de las 2100 canciones queda en NULL → lo llena la F2.
  - **Blast radius de la carga en BD:** el CSV no cambia al cargarlo (sha256 `c72a5c8d0f3611be` antes = después, [`evidencia/load-songs.txt`](evidencia/load-songs.txt)) y los tests de carga solo tocan `upspotify_test`.
