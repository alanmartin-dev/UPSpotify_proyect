# Fase 02 — Preprocesamiento NLP

> Flujo de datos de la fase (con *Numb* y consultas reales paso a paso): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-03 · Rama: `backend` · Commit: `5290b36`

## 1. Qué se hizo
- **Objetivo:** convertir cada canción, y cada consulta, en la lista de términos limpios que usará el modelo vectorial.
- **Requisito del PDF que cubre:** prepara **R1** ("con un modelo coseno vectorial se deberá encontrar las 10 canciones más similares"). El modelo vectorial necesita texto normalizado. También alimenta la sección *Materiales y Métodos* del informe (pseudocódigo del preprocesamiento).
- **Resultado:** las 2100 canciones tienen `songs.clean_text` en Postgres. Ninguna quedó vacía y tienen 185 términos de media. Las 2100 se pueden encontrar buscando su propio título.

| Archivo | Para qué |
|---|---|
| `app/nlp/preprocess.py` | `normalize()`, `TextPreprocessor`: `tokenize`, `document`, `song_document`, `query`, `steps` |
| `app/nlp/preprocess_songs.py` | tabla `songs` → `clean_text` (solo pendientes; `--all` recalcula) |
| `app/nlp/nlp_report.py` | estadísticas por etapa y términos más frecuentes por género |
| `app/domain/ports.py` | puerto `Preprocessor` (lo usarán F3/F4) |
| `app/cli.py` | `preprocess [--all]`, `nlp-steps "texto" [--lang]`, `nlp-report --out` |
| `Dockerfile` | stopwords de NLTK descargadas **dentro de la imagen** (sin red en ejecución) |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Implementación propia siguiendo `scriptexamen.py` (NLTK) | spaCy / `TfidfVectorizer` con su tokenizer | es lo que se defiende oralmente; cada paso se puede mostrar con `nlp-steps` |
| Quitar tildes y ñ **antes** de filtrar stopwords y de aplicar el stemmer | dejarlas (versión 2 del script) | Snowball quita las tildes pero no la ñ ("niño"→`niñ`, "nino"→`nin`) y las stopwords llevan tilde ("más" sí, "mas" no). Verificado con una prueba previa |
| Stopwords español ∪ inglés | solo las del idioma de la canción | las consultas no traen idioma; canciones que mezclan idiomas |
| Stemmer por idioma de la canción (Snowball-es / Porter-en) | un solo stemmer | cada stemmer solo sirve para su idioma |
| Consulta: stems de **ambos** idiomas | detectar el idioma de la consulta | `langdetect` falla con 2–3 palabras |
| **Título indexado completo** + fallback sin filtrar en consultas vacías | stopwords en todo el texto | **decisión del usuario**: 46/2100 títulos eran solo stopwords ("Only You", "Tú", "Nada", "Sintiendo") e imposibles de encontrar por título |
| Se conservan los dígitos | quitarlos | "99 Problems", "7", "1990 (Mil Nueve Noventa)" |
| Interjecciones ("oh", "yeah") se quedan | añadirlas a las stopwords | TF-IDF (F3) las penaliza por idf al aparecer en casi todas las canciones; se puede comparar en F9 |
| Texto del documento = título + artista + letra | solo letra | el PDF busca por título ("Vivo por amarte") y es natural buscar por artista |

## 3. Pseudocódigo
```
normalize(t):    t ← minúsculas(t); quitar "[...]"; quitar tildes/ñ; [^a-z0-9]+ → " "
tokenize(t):     [w ∈ split(normalize(t)) | len(w) > 1 ∧ w ∉ stopwords_es ∪ stopwords_en]

song_document(título, artista, letra, idioma):
    stem ← Snowball_es si idioma = es, si no Porter_en
    devolver [stem(w) | w ∈ split(normalize(título))]           # título completo
           + [stem(w) | w ∈ tokenize(artista + letra)]          # resto filtrado

query(q):
    ws ← tokenize(q);  si ws = ∅: ws ← split(normalize(q))      # fallback
    devolver ⋃ { stem_es(w), stem_en(w) } para cada w ∈ ws     # conserva repeticiones
```
Diagrama de flujo completo en [PIPELINE.md](PIPELINE.md).

## 4. Cómo se probó

**Tests (TDD): rojo → verde.** Rojo inicial: `ModuleNotFoundError` de `app.nlp.preprocess` ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)). Verde final: **115/115** (F0 + F1 + F2) ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)).

| Grupo de tests | Qué garantizan |
|---|---|
| `test_preprocess.py` (24) | normalización (tildes, ñ, etiquetas, dígitos), stopwords con y sin tilde, stemming por idioma, consulta en ambos idiomas, la consulta alcanza cada término del documento, títulos solo de stopwords encontrables, fallback solo cuando hace falta, `steps` |
| `test_preprocess_songs.py` (3, integración) | llena `clean_text` con título+artista+letra, idempotencia (solo pendientes), `--all` |
| `test_nlp_report.py` (2) | estadísticas por etapa y gráficos |

**Incidencias durante el TDD (registradas con honestidad):**
- `test_nlp_report`: el fixture tenía un **empate** de frecuencias ("numb", "rot" y "corazon" con 2 cada uno). Se corrigió el **dato** del fixture (3 × "roto"), no la aserción.
- Al decidir "título completo", 2 tests describían el comportamiento anterior: `query("de la que") == []`, que ahora usa fallback, y `query("only love") == ["love"]`, que olvidaba que la consulta usa los dos stemmers (`lov` y `love`). Se actualizaron a la especificación nueva, comprobando lo esencial: que no haya fallback cuando hay contenido.
- El rojo del test de la etapa "documento" de `nlp-report` no quedó visible en la salida capturada; el test pasa ahora, pero ese rojo no está confirmado.

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | el preprocesamiento es determinista (sin aleatoriedad). Muestra de 1000 títulos para medir consultas: `random.Random(42)` |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16` |
| Repeticiones (N) | 5, tras 1 de calentamiento |
| Resultado | **5/5** recálculos del `clean_text` de las 2100 canciones **idénticos al guardado en la BD** (sha256 `3347862aa09a69c4…`) |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | nltk 3.10.4 (stopwords es 313 · en 198) · SQLAlchemy 2.1.9 |

**Tiempos** ([`evidencia/timings.csv`](evidencia/timings.csv))
| Operación | Media | Desv. | N |
|---|---|---|---|
| Preprocesar las 2100 canciones | 5485 ms | 327 ms | 5 |
| Preprocesar 1 consulta (media de 1000 títulos) | **0,074 ms** | 0,001 ms | 5 |
| Crear `TextPreprocessor` (carga stopwords) | 1,67 ms | 0,12 ms | 5 |

**Estadísticas del corpus** ([`evidencia/nlp-stats.json`](evidencia/nlp-stats.json))
| Etapa | Tokens | Vocabulario | Tokens/canción |
|---|---|---|---|
| tokens (normalizado) | 801 393 | 32 035 | 381,6 |
| sin stopwords | 386 373 (−52 %) | 31 650 | 184,0 |
| stemming | 386 373 | 20 882 (−34 %) | 184,0 |
| **documento** (título completo) | 388 539 | 21 016 | 185,0 |

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| Specs de la PC | ![](img/01-env.png) |
| TDD rojo | ![](img/02-pytest-rojo.png) |
| TDD verde 115/115 | ![](img/03-pytest-verde.png) |
| Reproducibilidad 5/5 y tiempos | ![](img/04-reproducibilidad-tiempos.png) |
| `preprocess --all` y 2.ª vez (0 pendientes) | ![](img/05-preprocess.png) |
| Blast radius: 2100/2100 títulos alcanzan su canción | ![](img/06-blast-radius.png) |
| Etapas sobre *Numb* (inglés) | ![](img/07-steps-numb.png) |
| Etapas sobre una canción en español | ![](img/08-steps-es.png) |
| `songs.clean_text` en Postgres | ![](img/09-clean-text-bd.png) |
| Tokens y vocabulario por etapa | ![](img/nlp-vocabulario-por-etapa.png) |
| Términos más frecuentes por género | ![](img/nlp-top-terminos-por-genero.png) |

## 6. Cómo probarlo tú
Desde `backend/`, con Postgres levantado (`docker compose up -d postgres`):
```bash
# 1. Reconstruir la imagen (incluye las stopwords de NLTK)
docker compose build search-service
# → "Image upspotify-search:dev Built"

# 2. Tests
docker compose run --rm search-service pytest -q
# → "115 passed"

# 3. Preprocesar (si ya está hecho, no hay nada pendiente)
docker compose run --rm search-service python -m app.cli preprocess
# → "processed=0  pending_before=0" (o processed=2100 la primera vez)

# 4. Ver cada etapa sobre un texto tuyo
docker compose run --rm search-service python -m app.cli nlp-steps "Mi corazón está roto de amor" --lang es
# → normalizado: "mi corazon esta roto de amor" · sin_stopwords: ['corazon', 'roto', 'amor'] · stemming: ['corazon', 'rot', 'amor']

# 5. Ver el resultado en la BD
docker compose exec postgres psql -U upspotify -d upspotify -c "SELECT title, left(clean_text, 60) FROM songs WHERE title IN ('Numb','Only You')"
# → Numb: "numb linkin park tire want feel faithless …" · Only You: "onli you alesso …"
```

## 7. Blast radius y pendientes
- **Hecho del que depende la F4:** una consulta debe **alcanzar** los documentos que contienen sus palabras. Si consulta y documento se procesan distinto (tildes, stopwords, stemmer, idioma), la búsqueda falla en silencio. **Probado ejecutándolo** sobre el corpus real: cada uno de los 2100 títulos, procesado como consulta, comparte términos con el `clean_text` de **su** canción en la BD → **2100/2100** ([`evidencia/blast-radius.txt`](evidencia/blast-radius.txt)). Antes de la decisión del título completo eran 2054/2054 alcanzables y 46 imposibles.
- **Qué podría romper:**
  - Cambiar la lista de stopwords o los stemmers obliga a `preprocess --all` (y a reindexar en la F3). `clean_text` no guarda con qué versión se generó.
  - El stem español de una palabra inglesa en la consulta ("love" → `lov`) puede coincidir con términos sin relación. Es un efecto menor, porque TF-IDF pesa por idf; se medirá en F4/F9.
  - Hay stems agresivos, como "Bomba Estéreo" → `bomb estere`. Es igual en consulta y documento, así que no rompe la búsqueda.
- **Pendientes:**
  - El gráfico de términos de hip hop muestra groserías e insultos reales de las letras. Hay que decidir si se censuran antes de usarlo en el informe.
  - Commit de F2: `5290b36` (sin push).
