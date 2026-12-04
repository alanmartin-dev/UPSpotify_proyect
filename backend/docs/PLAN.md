# UPSpotify — Plan del backend por fases

Proyecto 1 de Machine Learning (UPS): buscador y recomendador de canciones con modelo vectorial coseno, más dos bonos (voz y embeddings de un LLM).
El frontend lo hace el dueño del repo; este plan cubre **solo el backend**. Deploy en VPS: **diferido**.

## Requisitos del PDF → fase

Revisado contra el PDF *Instrucciones Proyecto 1 ML*: no contiene instrucciones fuera de lo listado aquí.

| # | Requisito (PDF) | Fase |
|---|---|---|
| R1 | Buscador web que, dada una consulta, devuelve el **top 10** de canciones más similares con **modelo coseno vectorial** | F2, F3, F4 |
| R2 | Para cada una, **3 recomendaciones** más similares, **distintas de las 10** | F5 |
| R3 | **Dataset propio**, recomendado extraer letras mediante una **API** | F1 |
| R4 | Mostrar un **pequeño fragmento** de la canción en la interfaz | F4 (snippet de letra) + `previewUrl` (audio 30 s) |
| R5 | Sistema **alojado en un servidor**, no solo local | Diferido |
| R6 | **Diagramas de bloques, pseudocódigo o flujogramas** de los procesos | Diagrama en cada bitácora de fase |
| B5 | (+1) Búsqueda tomando como entrada **un fragmento de canción** vía **speech recognition** | F7 |
| B6 | (+1) Mismo proceso de R1–R2 con **embedding generado por un LLM** | F8 |
| E | Entregar código Python, dataset, diagramas (+ informe LNCS 6–12 pp., fuera del backend) | F9 alimenta el informe |

## Correcciones respecto al plan original

1. **Contrato JSON**: se usa el del front (`docs/api-contract.md`): `results` + `related` (mapa por id) + `meta`, campos en inglés, **exactamente 10** resultados (no se filtra `score > 0`), `score` ∈ [0,1].
2. **TF-IDF propio** con las fórmulas del `scriptexamen.py` en vez de `TfidfVectorizer` (que usa idf suavizado con ln): es lo que se defiende oralmente.
3. **Sin gateway Node ni Redis**; **iTunes + LRCLIB** en vez de Spotify + Genius (Spotify ya no da `preview_url` a apps nuevas; el front necesita audio reproducible).
4. **Embeddings con Qwen3-Embedding-0.6B** (basado en el LLM Qwen3) en vez de MiniLM (discutible como "LLM").
5. Bugs del script NLP corregidos (ver F2).

---

## F0 — Esqueleto

- Estructura `search-service/app/{domain,nlp,retrieval,ingest,infra,services,api}` + `cli.py`; `tests/`.
- `docker-compose.yml` con `pgvector/pgvector:pg16` y `search-service`; `.env.example`.
- `requirements.txt` con versiones fijas; pytest.
- ORM SQLAlchemy: `Song`, `SongEmbedding`, `SearchLog`, `ExperimentRun` (ver `INFRA.md §4`).
- Helpers de evidencia: `python -m app.cli env` (specs de la PC → JSON) y `python -m app.cli capture --out X.png -- <cmd>` (consola → PNG).

**Prueba:** `docker compose up -d postgres` → `pytest` verde → tablas visibles con `\dt`.

## F1 — Dataset

1. Lista semilla de artistas por género (`rock`, `electronic`, `hiphop`) en `ingest/seeds.yaml`; en electrónica, artistas con voz.
2. iTunes Search API (`entity=song`, `attribute=artistTerm`): `trackId`, título, artista, álbum, año, duración, carátula, `previewUrl`, `primaryGenreName`. Respeta el límite de peticiones (~20/min).
3. LRCLIB `GET /api/get?artist_name&track_name&album_name&duration` → `plainLyrics`.
4. Caché cruda en `data/raw/` por petición (idempotente: si existe, no se vuelve a pedir).
5. Limpieza: sin letra o instrumental, letra muy corta, duplicados (live, remix, remaster, versiones), género que no coincide.
6. Muestreo balanceado por género con **seed fija**.

**Entregable:** `data/canciones.csv` (~1500–3000) + estadísticas (canciones por género/artista/idioma, longitud de letras).

## F2 — Preprocesamiento NLP

Pipeline de `scriptexamen.py`, corregido, en una sola función usada por corpus y consulta:
```
preprocess(texto, idioma):
    t ← minúsculas(texto)
    t ← quitar "[...]" (etiquetas Chorus/Verse)
    t ← reemplazar [^a-z0-9áéíóúüñ]+ por " "
    tokens ← split(t)
    tokens ← [w ∈ tokens | w ∉ stopwords_es ∪ stopwords_en y len(w) > 1]
    tokens ← stem(w, idioma) para cada w      # Snowball(es) | Porter(en)
    devolver tokens

preprocess_query(q):
    devolver stem_es(tokens) ∪ stem_en(tokens)   # langdetect no es fiable con textos cortos
```
Idioma de cada canción: `langdetect` con `DetectorFactory.seed = 0`.
Bugs eliminados: `!pip`, `import np as numpy`, `len(union)3`, `coseno_vectorial` mal indentada, división por cero si `df=0`, funciones duplicadas, stopwords de un solo idioma.

## F3 — TF-IDF propio

```
tf[t,d]  = conteo de t en d
wtf      = 1 + log10(tf)  si tf > 0, si no 0
df[t]    = nº de documentos con tf > 0
idf[t]   = log10(N / df[t])
w[t,d]   = wtf · idf
d̂        = w[:,d] / ‖w[:,d]‖₂      (si ‖·‖ = 0 → vector 0)
```
Implementado con `scipy.sparse`; artefacto `models/tfidf.joblib` (vocabulario, idf, matriz normalizada, ids).
**Prueba:** mini corpus de 3 documentos calculado a mano (test TDD) + equivalencia con la versión en listas puras del script.

## F4 — Búsqueda top 10

```
buscar(q, k=10):
    v ← tfidf(preprocess_query(q)) normalizado
    scores ← M · v                     # coseno = producto punto de unitarios
    top ← k índices con mayor score (desempate estable por id)
    para cada canción: snippet ← 2–4 líneas de la letra original que contengan
                                  términos de q; si no hay, las primeras líneas
```
**Prueba:** siempre exactamente 10, orden descendente, `score` ∈ [0,1], la canción buscada por título exacto aparece en el top.

## F5 — Recomendación

```
S ← vecinos más cercanos canción×canción (precalculados, top 50 por canción)
excluir ← ids del top 10
para cada canción c del top 10:
    recs ← primeros 3 vecinos de c que no estén en excluir
    excluir ← excluir ∪ recs           # no se repiten entre grupos
```
**Prueba (propiedades):** 3 exactas por canción, disjuntas del top 10 y entre grupos.

## F5b — Idioma, bigramas y género (ideas del equipo)

Mejoras medidas de las ramas de Alan y Katsuro, sin salir del coseno vectorial
([bitácora](fases/fase-05b-idioma-bigramas-genero/README.md)):
- términos con prefijo de idioma (`es:parti` ≠ `en:parti`) y bigramas dentro de la misma línea;
- recomendaciones: primero las del mismo género, completadas con el resto, mostradas por coseno ↓;
- filtro de género opcional elegido por quien busca (`search --genre`).
**Prueba:** tests de propiedades + `pytest -m corpus` + benchmarks Jamendo/MSD antes → después.

## F6 — API

FastAPI: `GET /api/health`, `GET /api/search`, `POST /api/search` según el contrato del front; CORS `http://localhost:5173`; `search_log` en cada consulta; modelos cargados una vez al arrancar.
**Prueba:** test de contrato (forma idéntica a `types.ts`) + skill `verify-backend` (`/pstack:create-verification-skill`) + front real con `VITE_API_BASE_URL`.
**Hecho** ([bitácora](fases/fase-06-api/README.md)): 17 tests de contrato + integración de `search_log`; blast radius por HTTP 1820/1820 respuestas con el contrato; ≈ 30 ms por búsqueda. `relatedK` y `genre` por petición. **Pendiente (fuera de `backend/`):** `HttpMusicRepository` en el front para la prueba con `VITE_API_BASE_URL`.

## F7 — Bono voz

`POST /api/search/audio` (multipart) → faster-whisper (`small`, int8, CPU) → texto → `SearchService` con `origin=voice`; la respuesta incluye `transcription`.
**Prueba:** audios de prueba en `experiments/audio/` (fragmentos cantados/hablados) → transcripción + ¿la canción correcta está en el top 10?
**Hecho** ([bitácora](fases/fase-07-voz/README.md)): `POST /api/search/audio` con faster-whisper `small` (CPU int8, idioma es/en, sin VAD). Medido con 60 previews de iTunes (30 s con música, seed 42): canción en el top 1 **80 %**, top 10 82 %, 9,8 ± 8,8 s por fragmento. El VAD (Alan, Katsuro) bajaba a 30–35 % (recorta el canto). **Pendiente (front):** grabar con `MediaRecorder` y enviar el audio; hoy `VoiceButton` usa la Web Speech API.

## F8 — Bono embeddings (Qwen3-Embedding-0.6B)

- `Embedder` con sentence-transformers; documento = `title + artist + lyrics`; consulta con el prompt de consulta del modelo; vectores normalizados (1024).
- `song_embeddings` en pgvector; búsqueda exacta `<=>`; recomendación igual que F5 pero con vecinos de embeddings.
- `?model=embed` selecciona el retriever (propuesta al front).
**Prueba:** los mismos tests de F4/F5 con el otro retriever.
**Pendiente desde F5b:** canciones bilingües (versos en el otro idioma de su canción). Comparar contra TF-IDF con los mismos 346 versos cruzados (top 1 = 0,908, ver `fases/fase-05b-idioma-bigramas-genero/evidencia/ablacion-idioma-por-linea.txt`).

## F9 — Experimentos

`python -m app.cli experiment experiments/configs/<exp>.yaml` (seed fija, N repeticiones):
- estadísticas del dataset + nube de palabras
- ejemplos de consultas con top 10 + recomendaciones
- tiempos de indexación y de consulta (TF-IDF, embeddings, voz), media ± desviación
- precision@10 de TF-IDF vs embeddings sobre ~10 consultas etiquetadas
- voz: WER de la transcripción y acierto de la búsqueda

Salida en `experiments/results/<exp>/<timestamp>/` + fila en `experiment_runs`.

---

## Checklist

- [x] F0 esqueleto · [x] F1 dataset · [x] F2 NLP · [x] F3 TF-IDF · [x] F4 búsqueda · [x] F5 recomendación · [x] F5b idioma, bigramas y género
- [x] F6 API (pendiente: conectarla desde el front) · [x] F7 voz (pendiente: el front envía el audio) · [ ] F8 embeddings · [ ] F9 experimentos
- [ ] Contrato extendido acordado con el front (`contract-proposal.md`)
- [ ] Deploy (diferido)
