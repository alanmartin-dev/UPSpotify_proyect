# Fase 04 — Búsqueda top 10 + fragmento de letra

> Flujo de datos de la fase (con "vivo por amarte" paso a paso): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-03 · Rama: `backend` · Commit: `fea883b`

## 1. Qué se hizo
- **Objetivo:** dada una consulta, devolver las **10 canciones más similares** por coseno, cada una con un **fragmento de su letra**. Solo se muestran canciones que comparten al menos una palabra con la consulta (score > 0); si no hay ninguna → "No se encontraron canciones relacionadas".
- **Requisitos del PDF que cubre:**
  - **R1:** "dada una consulta devuelva el top ten de las diez canciones más similares … con un modelo coseno vectorial".
  - **R4:** "se presente un pequeño fragmento de la canción en el interfaz gráfico".
- **Resultado:** búsqueda completa en **6,2 ms**. Sobre 300 canciones al azar (seed 42), la canción buscada aparece en el top 10 el **100 %** de las veces por título o por título + artista, y el **80,7 %** por un verso de la letra.

| Archivo | Para qué |
|---|---|
| `app/services/search_service.py` | `SearchService.search()` (caso de uso) y `top_k()` |
| `app/retrieval/title_boost.py` | `TitleBoostedRetriever`: 0,9·coseno(canción) + 0,1·coseno(título) |
| `app/retrieval/snippet.py` | `SnippetExtractor`: fragmento de 3 líneas de la letra original |
| `app/infra/repositories.py` | `SongRepository` en memoria (tests) y Postgres (runtime) |
| `app/domain/models.py` | `Query`, `SongRecord`, `RankedSong`, `SearchResult` |
| `app/domain/ports.py` | `Retriever.scores(Query)`, `SongRepository`, `Preprocessor.query_all` |
| `app/nlp/preprocess.py` | `query_all()`, `title_terms()` y caché (`lru_cache`) de los stemmers |
| `app/retrieval/build_index.py`, `tfidf.py` | también construye y guarda el índice de títulos (`tfidf_title`) |
| `app/cli.py` | `search`, `songs`, `check-song`, `corpus-eval` y `make_tfidf_search_service()` (composición de dependencias) |
| `app/services/evaluation.py` | `song_rank`, `pick_verse`, `evaluate_songs`: en qué puesto queda cada canción del corpus |
| `tests/test_corpus.py` | **tests sobre el corpus real** (`pytest -m corpus`): umbrales mínimos de calidad con las 2100 canciones |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| **Más peso al título: α = 0,9** (decisión del usuario) | TF-IDF puro (α = 1); título repetido ×2/×3; fusión α = 0,7 | **Medido en las 2100 canciones** ([`evidencia/experimento-peso-titulo.txt`](evidencia/experimento-peso-titulo.txt)): con α = 0,9 la búsqueda por título pasa de top 10 90,4 % a 98,3 %, y por verso solo baja 1,5 puntos (lo que usará la voz en F7). α = 0,7 hundía el verso al 68 %; repetir el título apenas mejoraba |
| **Canal de título simétrico:** el título recibe la consulta *completa* (`full_terms`) | la misma consulta filtrada para ambos canales | el título se indexa sin quitar stopwords (F2). **Medido:** mejora a la vez título (top 1 78,3 → 81,9 %), título+artista (88,0 → 90,8 %) y verso (43,3 → 45,9 %), sin perder nada ([`evidencia/experimento-titulo-sin-stopwords.txt`](evidencia/experimento-titulo-sin-stopwords.txt)) |
| Objeto `Query(text, terms, full_terms)` en el puerto `Retriever` | pasar solo una lista de términos | cada retriever toma lo que necesita; los embeddings (F8) necesitarán `text` |
| `TitleBoostedRetriever` como clase nueva que combina dos índices | cambiar `TfidfIndex` o `SearchService` | Open/Closed: ni el modelo de la F3 ni el servicio cambian |
| **Solo canciones con score > 0** (hasta 10); ninguna → `no_match` + "No se encontraron canciones relacionadas" (corrige la primera versión) | rellenar hasta 10 (contrato "exactamente topK"); umbral mayor, p. ej. 0,1 | **detectado por el usuario** con `search "99"`: solo 6 canciones contienen "99" y las posiciones 7–10 eran las de **id más bajo** con score 0 (sin relación). Score 0 = ninguna palabra en común. Un umbral mayor no sirve: "receta de pollo al horno" (0,167, coincidencia accidental por `horn`) supera a "vivo por amarte" (0,126). Propuesto al front en `docs/contract-proposal.md` §4 |
| Empates por id | orden arbitrario | resultado determinista |
| Fragmento = 3 líneas desde la línea con más términos de la consulta | primeras líneas siempre | muestra *por qué* coincide la canción (p. ej. "Déjame amarte en vida") |
| `lru_cache` en los stemmers | sin caché | los fragmentos aplicaban el stemmer a cada línea de 10 letras en cada búsqueda: **28,7 → 6,2 ms**. El `clean_text` de la F2 sale idéntico (2100/2100) |

## 3. Pseudocódigo
```
search(texto, k = 10):
    q ← Query(texto, terms = query(texto), full_terms = query_all(texto))
    s ← 0,9 · coseno(índice_canción, q.terms) + 0,1 · coseno(índice_título, q.full_terms)
    top ← hasta k índices con s > 0, por s descendente (empate → id menor)
    si top = ∅: devolver no_match ("No se encontraron canciones relacionadas")
    canciones ← SongRepository.get_many(ids de top)
    para cada canción c en top:
        líneas ← líneas no vacías de c.letra
        mejor ← argmax_i |stems(líneas[i], c.idioma) ∩ q.terms|
        fragmento ← líneas[mejor : mejor + 3]   (o las 3 primeras si nada coincide)
    devolver SearchResult(texto, q.terms, [(c, s[c], fragmento)], modelo, ms, N)
```

## 4. Cómo se probó

**Tests (TDD): rojo → verde.** Rojo inicial: `ModuleNotFoundError` de `snippet` y `search_service` ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)). Verde final: **159/159** (F0–F4) + **4/4 tests sobre el corpus real** (`pytest -m corpus`) ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)).

| Test | Qué garantiza |
|---|---|
| `test_search_service.py` (8) | k resultados, orden descendente, empates por id, **nunca canciones con score 0**, **`no_match` sin consultar la BD**, consulta vacía → `no_match`, datos de la canción + fragmento, `Query` con `terms` y `full_terms`, k mayor que el corpus |
| `test_snippet.py` (6) | línea con los términos, sin tildes ni mayúsculas, la de más términos distintos, fallback, última línea, letra corta |
| `test_title_boost.py` (8) | fórmula α, cada canal recibe sus términos, índices alineados, α válido, `query_all`, `title_terms`, el título levanta a "Numb", artefacto con nombre |
| `test_build_index.py` (+1) | índice de títulos guardado y alineado |
| `test_repositories.py` (1, integración) | Postgres y memoria devuelven los mismos `SongRecord` |
| `test_evaluation.py` (3) | puesto de una canción con el mismo desempate que `top_k`, verso reproducible, informe de aciertos |
| `test_corpus.py` (4, `-m corpus`) | **con tus 2100 canciones**: todas evaluadas; título top 10 ≥ 99 %; título + artista top 10 ≥ 99 %; verso top 10 ≥ 78 % (piso medido en esta fase) |

**Incidencias (registradas con honestidad):**
- **Afirmación incorrecta corregida:** al proponer α = 0,9 dije que con ese valor "numb" devolvía "Numb" primero. **No lo había verificado y es falso**: "Numb" sube de 0,271 a 0,344, pero "PROGRESSO" (0,448) sigue primera. Para que "Numb" ganara haría falta α ≤ 0,81, lo que hunde la búsqueda por verso. Se mantiene α = 0,9 porque las métricas agregadas sí son correctas.
- `test_repositories.py` se escribió después de `PostgresSongRepository`, así que su rojo no está confirmado.
- `test_evaluation`: el fixture usaba títulos que se contenían entre sí ("Titulo1" ⊂ "Titulo10") con un retriever falso que compara por subcadena; se corrigió el **dato** (títulos A…L), no la aserción.
- Los umbrales de `test_corpus.py` se fijaron **con la medición** de `corpus-eval` sobre las 2100 (99,7 % / 99,9 % / 82,2 %), dejando margen; no se ajustaron para que pasaran.
- **Cambio de especificación "exactamente 10" → "score > 0":** el test `test_always_fills_k_results_even_when_few_songs_match` exigía el relleno; se reemplazó por `test_songs_with_score_zero_are_never_returned` y se añadieron los de `no_match`. Rojo: `ImportError: NO_MATCH_MESSAGE` ([`evidencia/pytest-rojo-no-match.txt`](evidencia/pytest-rojo-no-match.txt)).
- El paso a `Query` cambió la firma del puerto: se actualizaron primero los tests (rojo: `ImportError: Query`) y después el código.

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | `random.Random(42)` para las muestras de consultas (300 canciones; versos de ≥ 6 palabras; 200 títulos para tiempos) |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16` |
| Repeticiones (N) | 5, tras 20 consultas de calentamiento |
| Determinismo | "amor eterno" 5 veces → mismo top 10 ✅ |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | numpy 2.5.5 · scipy 1.18.1 · nltk 3.10.4 · SQLAlchemy 2.1.9 |

**Tiempos por etapa** ([`evidencia/timings.csv`](evidencia/timings.csv), media por consulta)
| Etapa | Media | Desv. |
|---|---|---|
| Arranque: cargar 2 índices + conectar (una vez) | 96,5 ms | — |
| Preprocesar la consulta | 0,035 ms | 0,023 |
| Coseno canción + título (2100) | 1,557 ms | 0,050 |
| Top 10 | 0,104 ms | 0,003 |
| Leer las 10 canciones de Postgres | 1,490 ms | 0,057 |
| Fragmentos (10 letras) | 3,347 ms | 0,461 |
| **Búsqueda completa** | **6,223 ms** | 0,139 |
| *Búsqueda completa sin `lru_cache` (medición previa)* | *28,661 ms* | — |

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| Specs de la PC | ![](img/01-env.png) |
| TDD rojo | ![](img/02-pytest-rojo.png) |
| TDD verde 154/154 | ![](img/03-pytest-verde.png) |
| "vivo por amarte" (ejemplo del PDF) | ![](img/04-search-vivo-por-amarte.png) |
| "numb" | ![](img/05-search-numb.png) |
| "corazón roto" | ![](img/06-search-corazon-roto.png) |
| "lose yourself" | ![](img/07-search-lose-yourself.png) |
| "Only You" (título hecho solo de stopwords) | ![](img/08-search-only-you.png) |
| Experimentos del peso del título | ![](img/09-experimentos-titulo.png) |
| Blast radius (898 consultas) | ![](img/10-blast-radius.png) |
| Tiempos por etapa | ![](img/11-tiempos.png) |
| F2 intacta con `lru_cache` | ![](img/12-f2-intacta.png) |
| `pytest -m corpus` (tests sobre tu corpus) | ![](img/13-pytest-corpus.png) |
| ANTES: "99" con 4 canciones de relleno (score 0) | ![](img/17-antes-search-99.png) |
| ANTES: "123" con 10 canciones sin relación | ![](img/18-antes-search-123.png) |
| DESPUÉS: "99" → solo las 6 relacionadas | ![](img/19-despues-search-99.png) |
| DESPUÉS: "123" → No se encontraron canciones relacionadas | ![](img/20-despues-search-123.png) |
| TDD rojo de `no_match` | ![](img/21-pytest-rojo-no-match.png) |
| Blast radius de score > 0 / `no_match` | ![](img/22-blast-radius-no-match.png) |
| `corpus-eval`: las 2100 canciones | ![](img/14-corpus-eval.png) |
| `check-song Numb --show` | ![](img/15-check-song-numb.png) |
| `check-song "De Música Ligera"` | ![](img/16-check-song-soda.png) |

## 6. Cómo probarlo tú
Desde `backend/`, con Postgres levantado (`docker compose up -d postgres`):
```bash
# 1. Tests
docker compose run --rm search-service pytest -q
# → "154 passed"

# 2. Construir los índices (canción completa + títulos)
docker compose run --rm search-service python -m app.cli index
# → aparecen models/tfidf.{npz,json} y models/tfidf_title.{npz,json}

# 3. Buscar (la consulta de ejemplo del PDF)
docker compose run --rm search-service python -m app.cli search "vivo por amarte"
# → 10 canciones en español; la 1.ª "Miedo — Caifanes" con el fragmento "Déjame amarte en vida …"

# 4. Una búsqueda por título
docker compose run --rm search-service python -m app.cli search "Only You" --k 3
# → 1.ª "Only You — Alesso & Sentinel"

# 5. Consultas sin relación con el corpus
docker compose run --rm search-service python -m app.cli search "123"
# → "No se encontraron canciones relacionadas"
docker compose run --rm search-service python -m app.cli search "99"
# → "6 canciones relacionadas" (solo las que contienen "99")

# 6. Probar UNA canción de tu corpus
docker compose run --rm search-service python -m app.cli songs "soda stereo"          # elige una (id, título, artista)
docker compose run --rm search-service python -m app.cli check-song "De Música Ligera"  # o el id: check-song 2015
# → su puesto buscando por título, título + artista y un verso de su letra (✅ top 1 / top 10 / ❌)
docker compose run --rm search-service python -m app.cli check-song 1634 --show         # + el top 10 completo

# 7. Evaluar TODAS las canciones de tu corpus
docker compose run --rm search-service python -m app.cli corpus-eval
# → título 99,7 % · título + artista 99,9 % · verso 82,2 % en el top 10, y la lista de las peores
docker compose run --rm search-service pytest -m corpus
# → "4 passed"
```

## 7. Blast radius y pendientes
- **Corrección posterior (score > 0 / `no_match`)** — [`evidencia/blast-radius-no-match.txt`](evidencia/blast-radius-no-match.txt): `"99"` → 6 resultados (mín. 0,0865); `"123"`, `"xyzqerty"`, `""` y `"🎵🎶"` → `no_match`; las **2100** canciones buscadas por su título → **0** `no_match`; 898 consultas → 6/6 invariantes OK (≤ 10, orden, score ∈ (0,1], sin repetidas, con preview, fragmento real). 51 consultas devuelven menos de 10 y 4 dan `no_match`. `pytest -m corpus` sigue 4/4.
- **Limitación semántica de TF-IDF (documentada, no corregible con un umbral):** compara **palabras**, no significado. "corridos tumbados" (género que no está en el corpus) devuelve canciones de rock porque "corridos" → `corr` (como "corre") y "tumbados" → `tumb` (como "tumba"); "receta de pollo al horno" coincide por `horn` (*horn* en inglés). Se medirá con los embeddings de la F8.
- **Hecho del que depende la F6** (y el front): toda respuesta cumple el contrato (≤ 10 con score > 0, orden descendente, sin repetidas, con `previewUrl` y un fragmento que es texto real de la letra), con cualquier consulta. **Probado ejecutándolo** con **898 consultas reales** (300 títulos, 300 título+artista y 290 versos con seed 42, más 8 casos raros: vacía, solo stopwords, emojis, texto inexistente…): **7/7 invariantes OK, 0 fallos** ([`evidencia/blast-radius.txt`](evidencia/blast-radius.txt)).
- **Calidad sobre TODO el corpus** (`corpus-eval`, 2100 canciones, [`evidencia/corpus-eval.txt`](evidencia/corpus-eval.txt)):

  | consulta | n | top 1 | top 10 | MRR |
  |---|---|---|---|---|
  | título | 2100 | 81,9 % | **99,7 %** | 0,889 |
  | título + artista | 2100 | 90,8 % | **99,9 %** | 0,945 |
  | verso | 2055 | 48,3 % | 82,2 % | 0,599 |

  Fuera del top 10 por título solo quedan 6 (puestos 11–15: "We Made You", "Your Love", "The World Is Yours"…, títulos de palabras muy comunes). Los versos que fallan son líneas hechas solo de stopwords ("You can have it all, but", "Do it, and do it again").
- **Calidad medida sobre la muestra de 300 del blast radius:**

  | consulta | top 1 | top 10 |
  |---|---|---|
  | título | 84,0 % | **100 %** |
  | título + artista | 94,3 % | **100 %** |
  | verso | 47,9 % | 80,7 % |
- **Qué podría romper:**
  - **Colisión del doble stemmer:** el stem español del inglés "lose" es `los`, que coincide con títulos en español ("Cómo Dueles en **los** Labios"). Es un efecto de dos decisiones de la F2 (doble stemmer + título completo). En "lose yourself" mete 2 canciones españolas en el top 3.
  - **"(feat. …)" diluye el título:** "Lose Yourself (feat. RDX & Moska)" (Major Lazer) queda **10.ª** buscando "lose yourself", porque los nombres del feat. restan peso al título.
  - Si se cambian los índices de la F3 sin reconstruir **los dos**, `TitleBoostedRetriever` lo detecta (`ValueError` si las filas no coinciden).
- **Hallazgo de la F1 (dataset):** 2 canciones tienen la letra mayoritariamente en **otro alfabeto** y están etiquetadas como `en`: "Sah Sah" (árabe, 100 % de letras no latinas) y "Jadi Buti" (hindi, 75 %). Al normalizar, su texto desaparece. Otras 3 tienen tramos en otro alfabeto (17–24 %). Propuesta: en `build_dataset`, descartar letras con > 30 % de letras no latinas (`non_latin_script`).
- **Pendientes / mejoras propuestas** (no aplicadas, para decidir):
  1. quitar los "(feat. …)" y "[…]" del índice de títulos (con la `normalize_title` de la F1);
  2. evaluar la colisión de stems entre idiomas en el experimento de la F9.
- Commit de F4: `fea883b` (sin push).
