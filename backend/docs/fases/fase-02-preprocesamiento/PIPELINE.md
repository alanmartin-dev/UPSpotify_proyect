# Pipeline — Fase 02: Preprocesamiento NLP

> Cómo una letra (y una consulta) se convierte en la lista de términos que usará el modelo vectorial. Bitácora: [README.md](README.md)

Basado en el pipeline de `scriptexamen.py` (`normalizar → tokenizar → remover_stopwords → stemizar`), corregido y adaptado a un corpus bilingüe.

## Vista general

![pipeline-general](img/pipeline-general.svg)

<sub>Fuente editable: [`img/pipeline-general.mmd`](img/pipeline-general.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>


**Ejemplo que se sigue:** el inicio de *Numb* (Linkin Park, `language = en`) y una consulta en español sin tildes.

## Pasos

### 1. Normalizar
- **Implementado en:** [`app/nlp/preprocess.py`](../../../search-service/app/nlp/preprocess.py) → `normalize()`
- **Reglas, en orden:**
  1. minúsculas;
  2. quitar etiquetas de sección `[Chorus]`, `[Verse 1: Eminem]` (regex `\[[^\]]*\]`);
  3. **quitar tildes y ñ** (Unicode NFKD, se eliminan los acentos combinantes: `á→a`, `ñ→n`, `ü→u`, `Ÿ→y`). Es lo mismo que hacía `sin_tildes` en el script original;
  4. todo lo que no sea `a-z` o `0-9` → espacio. Se conservan los **dígitos**, por títulos como "99 Problems", "7" o "1990".
- **Ejemplo real:**
  ```
  entrada : [Chorus] I'm tired of being what you want me to be Feeling so faithless, lost under the surface
  salida  : i m tired of being what you want me to be feeling so faithless lost under the surface
  ```
  ```
  entrada : [Chorus]\nCorazón, ¡ROTO! [Verse 1: Eminem] Niño
  salida  : corazon roto nino
  ```

### 2. Tokenizar
- `split()` por espacios.
- **Ejemplo:** `['i', 'm', 'tired', 'of', 'being', 'what', 'you', 'want', 'me', 'to', 'be', 'feeling', 'so', 'faithless', 'lost', 'under', 'the', 'surface']`

### 3. Quitar stopwords (letra y artista)
- **Implementado en:** `TextPreprocessor.tokenize()`
- **Lista:** stopwords de NLTK en **español (313) ∪ inglés (198)**, también normalizadas sin tildes, para que "más" y "mas" se traten igual. Se usa la unión porque una canción puede mezclar idiomas y las consultas no traen idioma.
- Se descartan también los tokens de **1 carácter**: restos de apóstrofos ("I'm" → `i`, `m`) o letras sueltas.
- **Ejemplo:** `['tired', 'want', 'feeling', 'faithless', 'lost', 'surface']`. De 18 tokens quedan 6.
- **En el corpus completo:** de 801 393 tokens quedan 386 373 (**−52 %**).

### 4. Stemming según el idioma de la canción
- **Implementado en:** `TextPreprocessor.document()` / `song_document()`
- `language` viene de la F1 (solo `es` o `en`):

  | idioma | stemmer | ejemplos |
  |---|---|---|
  | `en` | Porter (NLTK) | feeling → `feel`, surface → `surfac`, tired → `tire`, problems → `problem` |
  | `es` | Snowball español (NLTK) | canciones → `cancion`, roto → `rot`, remedio → `remedi`, confiaré → `confiar` |
- **Ejemplo:** `['tire', 'want', 'feel', 'faithless', 'lost', 'surfac']`
- **En el corpus completo:** el vocabulario baja de 31 650 a 20 882 términos (**−34 %**). "feel", "feeling" y "feels" pasan a ser un solo término.

### 5. Documento de la canción = título completo + artista + letra
- **Implementado en:** `TextPreprocessor.song_document(title, artist, lyrics, language)`
- El **título se indexa completo**: normalizado y con stemming, **sin** quitar stopwords. Motivo: 46 de 2100 títulos están hechos solo de stopwords ("Only You", "I'll Be There", "Tú", "Nada", "Sintiendo") y sin esto serían imposibles de encontrar por su título.
- **Ejemplo:** *Only You* (Alesso) → `onli you alesso sentinel know alright keep danc …`
- **Se guarda en:** `songs.clean_text`, los términos separados por espacio.

### 6. Guardar en la base de datos
- **Implementado en:** [`app/nlp/preprocess_songs.py`](../../../search-service/app/nlp/preprocess_songs.py) → `preprocess_songs()`
- **Comando:** `python -m app.cli preprocess` procesa solo las canciones con `clean_text IS NULL`; `--all` las recalcula todas.
- **Idempotente:** `load-songs` (F1) pone `clean_text = NULL` cuando cambia una letra, así que solo se reprocesan esas.
- Todo se guarda en una transacción, con una sola sentencia `UPDATE … WHERE id = :id` ejecutada en lote.
- **Fila real:**
  ```
   title | language | terminos | clean_text
   Numb  | en       |      114 | numb linkin park tire want feel faithless lost surfac know expect put …
  ```

### 7. Consulta (se usa en la F4)
- **Implementado en:** `TextPreprocessor.query(text)`
- Usa la **misma** normalización y las mismas stopwords que los documentos. Con dos diferencias:
  - **Stemming con los dos idiomas:** en una consulta corta no se puede saber el idioma, así que cada token se stemiza con Snowball-es **y** Porter-en y se conservan las dos formas. Así la consulta alcanza documentos de los dos idiomas.
  - **Fallback:** si después de quitar stopwords la consulta queda vacía ("only you", "tú"), se usan sus tokens sin filtrar, que coinciden con el título completo indexado en el paso 5.
- Se conservan las repeticiones ("love love" → 2 veces `love`), porque la F3 las necesita para el TF de la consulta.
- **Ejemplos reales** (`python -m app.cli nlp-steps "…"`):
  ```
  "I'm tired … surface"  → ['tir', 'tire', 'want', 'feeling', 'feel', 'faithless', 'lost', 'surfac']
  "el nino del corazon"  → incluye 'nin' y 'corazon' = los stems del documento "El niño del corazón"
  "Only You"             → ['only', 'onli', 'you']   ∩ documento = ['onli', 'you']
  "Sintiendo"            → ['sint', 'sintiendo']     ∩ documento = ['sint']
  ```

## Correcciones respecto a `scriptexamen.py`
| En el script | Ahora | Motivo |
|---|---|---|
| `normalizar`, `tokenizar`, `stopwords_set` definidos **dos veces** con reglas distintas (con y sin quitar tildes) | una sola implementación (`TextPreprocessor`) | corpus y consulta deben procesarse igual |
| stopwords de **un solo** idioma (el detectado de la página) | español ∪ inglés | corpus bilingüe |
| `stemizar` con `isinstance` para listas o palabras sueltas | `document()` y `query()` con tipos claros | — |
| `!pip install` (Colab) | dependencia fija en `requirements.txt` y stopwords dentro de la imagen Docker | reproducible y sin red |
| tildes quitadas solo en una versión | siempre, antes de filtrar y de aplicar el stemmer | "corazon" = "corazón", "nino" = "niño" |

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? | Cómo se regenera |
|---|---|---|---|
| Términos de cada canción | Postgres → `songs.clean_text` | ❌ (volumen Docker) | `python -m app.cli preprocess --all` (~5,5 s) |
| Stopwords de NLTK | imagen Docker `/usr/local/share/nltk_data` | ❌ | `docker compose build search-service` |
| Estadísticas del preprocesamiento | `docs/fases/fase-02-preprocesamiento/evidencia/nlp-stats.json` | ❌ (docs local) | `python -m app.cli nlp-report --out …` |

## Comandos
```bash
docker compose run --rm search-service python -m app.cli preprocess          # solo pendientes
docker compose run --rm search-service python -m app.cli preprocess --all    # recalcular todo
docker compose run --rm search-service python -m app.cli nlp-steps "Corazón partío" --lang es
docker compose run --rm search-service python -m app.cli nlp-report --out /workspace/tmp-nlp
```
