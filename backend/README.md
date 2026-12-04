# UPSpotify — Backend

Buscador de canciones que recibe una consulta en texto (por ejemplo, *"música ligera"*) y devuelve
un **top 10** de canciones parecidas. Cada canción incluye un fragmento de su letra y **3
recomendaciones** que no forman parte del top 10.

El proyecto está pensado para probarse fácil, entenderse rápido y poder compararse: tiene tres
modos de búsqueda, evaluación automática, tests y una API lista para desplegar.

---

## 1. Explicación fácil: ¿qué hace y por qué?

Imagina que tienes 233 canciones y quieres encontrar las que mejor responden a lo que pides.
El sistema lo hace en tres pasos:

1. **Compara las palabras exactas.** Es como buscar en el índice de un libro: si pides "rock",
   mira dónde aparece esa palabra. A esto se le llama **TF-IDF** y se mide con **similitud coseno**.
2. **Compara el significado.** Convierte cada canción en una "flecha" de números (un **embedding**)
   que representa de qué habla. Así "música triste" puede encontrar una balada de desamor aunque
   la letra no diga la palabra "triste".
3. **Aplica sentido común musical.** Una capa de **intención** reconoce géneros, estados de ánimo y
   actividades ("rock", "romántico", "para bailar", "para estudiar") y filtra o prioriza los
   géneros correctos.

El modo recomendado para la interfaz es **`hybrid`**, porque usa las tres capas. El modo `tfidf`
se deja "puro" a propósito, para poder demostrar en el informe qué aporta cada cosa.

### La similitud coseno, en simple

Cada canción y cada consulta se convierten en una flecha llena de números. El **coseno** mide el
ángulo entre dos flechas:

- **1.0** → apuntan en la misma dirección (contenido muy parecido).
- **0.0** → son perpendiculares (no comparten nada).

No es un porcentaje de "éxito": es una medida de parecido. Un 0.50 significa "la mitad de
alineadas", no "50% correcto".

### Los bigramas, en simple

Un **bigrama** es un par de palabras que se trata como una sola idea. `"música ligera"` se guarda
también como `"musica|ligera"`, para que la frase pese más que las palabras sueltas. Ayuda con
frases como *"te quiero"*, *"para bailar"* o *"rock and roll"*. No arregla casos de una sola
palabra (por ejemplo, *"rock"* dentro de *"they rock me"*); para eso está la capa de intención.

### Tres ejemplos concretos

**Consulta: `"música ligera"`**

- Intención detectada: `musica_ligera` → pop, balada, acústico, indie (y rock con poco peso).
- Resultado esperado: *De Música Ligera* (Soda Stereo) en el puesto 1, y después baladas/pop/acústico
  como *Tacones Rojos*, *Delicate*, *Amárrame*, *The Blower's Daughter*.
- Cada una trae 3 recomendaciones del mismo estilo.

**Consulta: `"rock"`**

- Intención detectada: `rock` → solo rock.
- Resultado esperado: AC/DC, Queen, Maná, Soda Stereo, Los Prisioneros.
- Ya no aparece Shakira por la frase *"they rock me"*.

**Consulta: `"para bailar"`**

- Intención detectada: `fiesta` → reggaetón, latin, pop, electrónica.
- Resultado esperado: Bad Bunny, Karol G, Daddy Yankee, J Balvin y similares.

---

## 2. Arranque rápido (unos minutos)

Requisitos: **Python 3.10 o superior**. El dataset real (`data/songs.csv`, 233 canciones) ya viene
incluido, así que **no hace falta descargar nada para probar**.

```bash
cd backend

python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Para una prueba rápida sin descargar modelos grandes, usa el modo `lsa` (funciona offline):

```powershell
# Windows PowerShell
$env:UPS_EMBEDDER="lsa"
python -m app.cli build
python -m app.cli search "musica ligera" --mode hybrid
```

```bash
# macOS / Linux
export UPS_EMBEDDER=lsa
python -m app.cli build
python -m app.cli search "musica ligera" --mode hybrid
```

Deberías ver el top 10 con su puntaje, un fragmento de letra y 3 recomendaciones por canción.

Para levantarlo como API:

```bash
python -m app.cli serve
```

Abre **http://127.0.0.1:8000/docs** y prueba `POST /api/search`:

```json
{
  "query": "musica ligera",
  "mode": "hybrid",
  "k": 10
}
```

### Mejor calidad (opcional): SBERT

`lsa` es rápido y offline, pero el modo híbrido brilla más con embeddings semánticos reales:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install sentence-transformers

# Windows PowerShell
$env:UPS_EMBEDDER="sbert"
# macOS / Linux: export UPS_EMBEDDER=sbert

python -m app.cli build
```

La primera vez descarga el modelo `paraphrase-multilingual-MiniLM-L12-v2` (unos 470 MB). Después
queda en caché. Cada consulta tarda menos de un segundo, pero **cada comando nuevo de la CLI vuelve
a cargar el modelo**; para una demo es mejor dejar `serve` corriendo.

### Si quieres regenerar el dataset

```bash
python -m app.ingest --per-artist 4
python -m app.cli build
```

El ingest usa **Deezer** (canciones populares) y **LRCLIB** (letras), sin API key. Las respuestas se
cachean en `data/cache/`, así que se puede cortar y reanudar. También puedes limitar los géneros:

```bash
python -m app.ingest --per-artist 4 --only-genres rock,pop,balada,reggaeton
```

Sin internet, puedes generar un dataset sintético de ejemplo:

```bash
python make_sample.py
```

---

## 3. ¿Qué devuelve una búsqueda?

Respuesta resumida de `"música ligera"` en modo `hybrid`:

```json
{
  "query": "música ligera",
  "mode": "hybrid",
  "intent": {
    "name": "musica_ligera",
    "genres": {"pop": 1.0, "balada": 1.0, "acoustic": 1.0, "indie": 0.6, "rock": 0.2},
    "matched": ["musica ligera"]
  },
  "notice": null,
  "took_ms": 432.1,
  "results": [
    {
      "id": 0,
      "rank": 1,
      "title": "De Música Ligera",
      "artist": "Soda Stereo",
      "genre": "rock",
      "lang": "es",
      "score": 1.0,
      "snippet": "De música ligera\nNada nos libra\nNada más queda",
      "recommendations": [
        {"id": 3, "title": "Cuando Pase El Temblor", "artist": "Soda Stereo", "genre": "rock", "score": 0.2701, "snippet": "..."},
        {"id": 2, "title": "En La Ciudad De La Furia", "artist": "Soda Stereo", "genre": "rock", "score": 0.2634, "snippet": "..."},
        {"id": 8, "title": "Oye Mi Amor", "artist": "Maná", "genre": "rock", "score": 0.1644, "snippet": "..."}
      ]
    }
  ]
}
```

- `score` es la similitud final (relativa, no un porcentaje de acierto).
- `snippet` es el fragmento de letra más relacionado con la consulta.
- `recommendations` siempre son 3 canciones distintas del top 10 y de la propia canción.
- `notice` avisa si no hubo suficientes resultados o si se amplió la búsqueda.

---

## 4. Cómo funciona por dentro

### 4.1 Pipeline de NLP (`app/nlp.py`)

Se aplica **igual** a las canciones y a las consultas, para que no haya diferencias entre indexar y
buscar:

1. Normalización Unicode, minúsculas y eliminación de acentos.
2. Limpieza de encabezados (`[Verse]`, `[Chorus]`), anotaciones (`(feat. ...)`, `(x2)`), URLs y correos.
3. Colapso de letras repetidas (`amoooor` → `amor`).
4. Contracciones y jerga (`don't` → `do not`, `pa'` → `para`, `lookin'` → `looking`).
5. Eliminación de stopwords en español e inglés y de muletillas musicales (`uh`, `yeah`, `oh`...).
6. Detección de idioma **por línea**, para letras bilingües.
7. Stemming por idioma (Snowball español, Porter inglés) con prefijo `es:` / `en:`.
8. Unigramas + **bigramas** dentro de cada línea.

### 4.2 Los tres modos (`app/engine.py`)

| Modo | Qué usa | Para qué sirve |
|---|---|---|
| `tfidf` | Coseno puro sobre título, artista y letra | Rúbrica y ablación: es literal y honesto |
| `embeddings` | Similitud semántica (SBERT, API, Ollama o LSA) | Demuestra el aporte del significado |
| `hybrid` | TF-IDF + embeddings + intención de género/ánimo | **Recomendado para la UI** |

En `hybrid`:

- Se mezcla el puntaje de palabras con el de significado.
- Se suma un prior de género/ánimo según la intención detectada.
- Si hay un título exacto (*De Música Ligera*), se conserva aunque su género no sea el esperado.
- Se filtran los candidatos a los géneros de la intención.

### 4.3 Recomendaciones (`Engine._recommend`)

Para cada canción del top 10 se calculan 3 recomendaciones usando título + artista + letra +
embeddings + género, con estas reglas:

- No se repite ninguna canción del top 10.
- No se recomienda la misma canción.
- Máximo 2 canciones por artista.
- Primero se prioriza el mismo género; si faltan, se usan los géneros de la intención.
- Si el dataset es muy pequeño, se completa con las más parecidas y se marca `fallback: true`.

### 4.4 Dataset (`data/`)

- `data/songs.csv`: 233 canciones reales, 59 artistas, 12 géneros, con letra y estado de ánimo.
- `data/artists.json`: 12 géneros y 60 artistas de referencia.
- `data/genres.json`: descripción y estados de ánimo por género.
- `data/eval_queries.csv`: 16 consultas reales para evaluar.
- `data/sample/`: dataset sintético para tests y para trabajar sin internet.

El índice (`data/index.joblib`) **no se versiona**: se reconstruye solo la primera vez o cuando
cambia el CSV o la configuración.

---

## 5. API

```bash
uvicorn app.api:app --host 0.0.0.0 --port 8000
# o
python -m app.cli serve --port 8000
```

| Endpoint | Descripción |
|---|---|
| `GET /api/health` | Estado, canciones, artistas, géneros y embedder |
| `POST /api/search` | `{"query":"musica ligera","mode":"hybrid","k":10}` |
| `GET /api/songs/{id}?full=true` | Detalle de una canción |
| `GET /api/genres` | Conteo de canciones por género |
| `POST /api/reload?rebuild=true` | Recarga o reconstruye el índice |
| `POST /api/search/audio` | Bonus: busca por audio transcrito (requiere `faster-whisper`) |

El CORS está abierto, así que el frontend puede llamar a la API desde otro puerto.

Ejemplo con PowerShell:

```powershell
$body = @{ query = "musica ligera"; mode = "hybrid"; k = 10 } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/search" -Method Post `
  -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 6
```

### Conectar el frontend

El frontend de este repositorio usa datos mock por ahora. Para conectarlo:

1. Levanta el backend en `http://127.0.0.1:8000`.
2. En el servicio de búsqueda del frontend, cambia el mock por
   `POST http://127.0.0.1:8000/api/search` con `{ "query": "...", "mode": "hybrid", "k": 10 }`.
3. Usa `results[].recommendations` para las 3 tarjetas que se despliegan en cada fila.

---

## 6. Evaluación

```bash
python -m app.cli eval --queries data/eval_queries.csv
```

Resultados con el dataset real (16 consultas):

| Modo | Resultados/consulta | P@10 género | P@3 recomendaciones | MRR | ms/consulta |
|---|---|---|---|---|---|
| `tfidf` | 5.94 | 0.21 | 0.24 | 0.43 | 274 |
| `embeddings` | 10.00 | 0.50 | 0.46 | 0.81 | 374 |
| **`hybrid`** | **10.00** | **0.99** | **0.99** | **0.94** | **378** |

- **P@10**: proporción del top 10 que pertenece a algún género esperado.
- **P@3**: proporción de recomendaciones del mismo conjunto de géneros.
- **MRR**: posición del primer acierto (más alto es mejor).

> Nota honesta para el informe: el `0.99` del híbrido mide género, y el híbrido ya filtra por
> género; por eso está alto "por construcción". La comparación más limpia del aporte semántico es
> `tfidf` (0.21) frente a `embeddings` (0.50). El híbrido demuestra el valor de sumar la capa de
> intención.

---

## 7. Tests

```bash
python -m unittest discover -s tests -v
```

Hay **13 tests**: NLP (stemming, bigramas, letras mixtas, limpieza de títulos), intención, búsqueda
híbrida, filtro por género, recomendaciones que excluyen el top 10, carga del índice y API.

---

## 8. Variables de entorno y ablaciones

| Variable | Efecto |
|---|---|
| `UPS_EMBEDDER` | `auto`, `sbert`, `lsa`, `api` u `ollama` |
| `UPS_ALPHA` | Peso de título+artista frente a letra en TF-IDF (0.6 por defecto) |
| `UPS_LAMBDA` | Peso de TF-IDF frente a embeddings en híbrido (0.5) |
| `UPS_INTENT=0` | Desactiva la capa de intención |
| `UPS_GENRE_BOOST` | Peso del prior de género |
| `UPS_MIN_SCORE` | Umbral para no rellenar con ruido |
| `UPS_NGRAM=0` | Desactiva bigramas |
| `UPS_LINE_LANG=0` | Desactiva la detección de idioma por línea |
| `UPS_PREFIX=0` | Vocabulario compartido entre idiomas |
| `UPS_SUBLINEAR=0` | TF lineal en vez de sublinear |
| `UPS_MAX_PER_ARTIST` | Tope de recomendaciones por artista (2) |

Copia `.env.example` si prefieres configurar por archivo.

---

## 9. Estructura del proyecto

```
backend/
├─ app/
│  ├─ api.py          # FastAPI: endpoints
│  ├─ cli.py          # build / search / eval / serve
│  ├─ config.py       # variables de entorno
│  ├─ embeddings.py   # SBERT, API, Ollama y LSA
│  ├─ engine.py       # TF-IDF, híbrido, filtros y recomendaciones
│  ├─ evaluate.py     # P@10, P@3, MRR y latencia
│  ├─ ingest.py       # Deezer + LRCLIB → songs.csv
│  ├─ intent.py       # reglas de género/ánimo/actividad
│  └─ nlp.py          # limpieza, stopwords, stemming y bigramas
├─ data/
│  ├─ songs.csv       # dataset real (233 canciones)
│  ├─ artists.json
│  ├─ genres.json
│  ├─ eval_queries.csv
│  └─ sample/         # dataset sintético para tests
├─ tests/
├─ Dockerfile
├─ requirements.txt
└─ README.md
```

---

## 10. Despliegue

```bash
docker build -t upspotify .
docker run -p 8000:8000 upspotify
```

El contenedor usa `UPS_EMBEDDER=lsa` por defecto para arrancar sin descargar modelos. Para mejor
calidad, añade `torch` + `sentence-transformers` a la imagen y usa `UPS_EMBEDDER=sbert`.

En un servidor real:

- Monta `data/` como volumen persistente.
- Ejecuta el ingest una vez (o versiona el CSV, como aquí).
- Deja el índice fuera de git: se reconstruye solo.
- Si el frontend se compila en `frontend/dist`, la API lo sirve desde la raíz.

---

## 11. Limitaciones conocidas y siguientes pasos

1. **Consultas sin sentido** (`"99"`, `"dfafafa"`): en `tfidf` devuelven 0 resultados correctamente,
   pero en `embeddings`/`hybrid` todavía devuelven un top 10 arbitrario. La causa es que la
   normalización min-max fuerza al mejor candidato a 1.0 y el umbral (`0.05`) es demasiado bajo.
   Arreglo propuesto: si TF-IDF no encuentra ningún término conocido y no hay intención, devolver
   vacío con un aviso; usar la similitud cruda para decidir si una canción entra.
2. **Arranque de la CLI**: cada comando vuelve a cargar el modelo SBERT (20–30 s la primera vez).
   Para demos, usa `serve` (carga una sola vez) o `UPS_EMBEDDER=lsa`.
3. **Consultas formadas solo por stopwords** (`"sin ti"`): el pipeline las elimina y TF-IDF no
   encuentra nada. Se puede mejorar conservando bigramas de títulos.
4. **Letras**: provienen de LRCLIB; revisa su licencia antes de publicar el dataset.
5. **Métrica de género**: el P@10 del híbrido está alto por construcción; para una evaluación más
   justa harían falta juicios humanos o etiquetas de título/artista.

---

## 12. Fuentes

- Canciones populares: **Deezer**.
- Letras: **LRCLIB**.
- Embeddings: **sentence-transformers** (`paraphrase-multilingual-MiniLM-L12-v2`), con respaldo
  **LSA** (TF-IDF + SVD) para funcionar sin descargas.
