# Propuesta de extensión del contrato de API (para el frontend)

El contrato actual (`docs/api-contract.md`, `frontend/src/services/types.ts`) se respeta tal cual. Para cumplir el PDF del proyecto el backend necesita **añadir** estos campos y rutas; todos son opcionales/aditivos, así que el front actual no se rompe.

## 1. Fragmento de letra (requisito 3 del PDF)

> "una vez que se ha resuelto la búsqueda se presente un pequeño fragmento de la canción en el interfaz gráfico"

Se propone un campo en `RankedTrack`:
```ts
export type RankedTrack = {
  track: Track;
  score: number;
  snippet?: string;   // 2–4 líneas de la letra que contienen términos de la consulta
};
```
Además `track.previewUrl` (audio de 30 s de iTunes) ya cubre el fragmento en audio.

## 2. Selector de modelo (bono 6: embeddings de un LLM)

```
GET /api/search?q=...&topK=10&relatedK=3&model=tfidf|embed     (por defecto tfidf)
POST /api/search { "query": "...", "topK": 10, "relatedK": 3, "model": "embed" }
```
`meta.model` indica el modelo usado (`"tfidf-cosine"` o `"qwen3-embedding-0.6b-cosine"`).

## 3. Búsqueda por voz (bono 5) — implementado en la F7

El PDF pide buscar "tomando como entrada un fragmento de una canción" con speech recognition. El reconocimiento del navegador funciona mal con música, así que se transcribe en el backend con Whisper (`small`):
```
POST /api/search/audio
Content-Type: multipart/form-data
  file: <audio webm/wav/mp3/m4a, ≤ 10 MB (≈ 30 s alcanza)>
  topK, relatedK, genre  (opcionales, mismos límites que /api/search)
```
Respuesta: el mismo `SearchResponse` más:
```ts
transcription: string;      // texto reconocido, para mostrarlo al usuario ("" si no entendió nada → noMatch)
meta.transcriber: string;   // "whisper-small"
meta.language: "es" | "en" | null;
meta.transcribeMs: number;  // tarda segundos (≈ 4 s por 10 s de audio en CPU): mostrar un estado "escuchando…"
meta.audioSeconds: number;
```
Errores: `400` archivo vacío · `413` más de 10 MB · `422` no es audio, género desconocido o campos inválidos · `503` la voz no está disponible (la búsqueda por texto sigue funcionando). `GET /api/health` trae `voice: "whisper-small" | null` para mostrar u ocultar el micrófono.

Frontend: grabar con `MediaRecorder` desde `VoiceButton` y enviar el blob como `file` (probado con webm/opus de 10 s: transcribe en ≈ 4 s y encuentra la canción).

## 4. Solo resultados con relación real (cambia "exactamente topK")

El contrato actual pide `results` con **exactamente `topK`** elementos. Con el corpus real eso obliga a
rellenar con canciones de **score 0**: canciones que no comparten **ninguna** palabra con la consulta
(p. ej. `"99"`: solo 6 canciones contienen "99"; las otras 4 eran las primeras de la base).

Se propone:
- `results` tiene **hasta** `topK` elementos, **todos con `score > 0`**, ordenados de mayor a menor.
- Si ninguna canción comparte palabras con la consulta:
  ```json
  { "query": "xyzqerty", "results": [], "related": {},
    "meta": { "model": "tfidf-cosine", "tookMs": 3, "candidates": 2100,
              "noMatch": true, "message": "No se encontraron canciones relacionadas" } }
  ```
- El front muestra `meta.message` cuando `results` está vacío.

- `related` tiene una entrada por cada canción de `results`, con **hasta** `relatedK` recomendaciones, todas
  con `score > 0` (coseno canción–canción), ninguna en `results` y sin repetirse entre grupos. Medido en
  8605 grupos reales: siempre hubo 3. Con `noMatch`, `related` es `{}`.

## 5. Filtro de género (opcional)

```
GET  /api/search?q=...&topK=10&relatedK=3&genre=rock|hiphop|electronic|all
POST /api/search { "query": "...", "topK": 10, "relatedK": 3, "genre": "rock" }
```
- Sin `genre`, o con `genre=all`, compiten todas las canciones (comportamiento actual). `all` sirve como opción "Todos" del selector.
- Con `genre`, `results` solo trae canciones de ese género (las recomendaciones ya priorizan el género de cada resultado).
- Género desconocido → `422` con `{"detail": "género desconocido 'pop'; válidos: electronic, hiphop, rock"}`.
- Los géneros válidos se obtienen de `GET /api/health` (campo `genres`), para llenar un selector.

## 6. Salud y errores

- `GET /api/health` → `{"status": "ok", "songs": 2100, "model": "tfidf-cosine · título α=0.9", "genres": ["electronic", "hiphop", "rock"]}`.
- Parámetros inválidos → `422` (formato estándar de FastAPI): `q` vacía o > 500 caracteres, `topK` fuera de 1–50, `relatedK` fuera de 0–10.
- Una consulta sin coincidencias **no** es un error: `200` con `noMatch` (§4).

## 7. Escala de `score`

`score` es el coseno tal cual, en [0, 1] como pide el contrato. Con letras reales suele quedar entre **0,02 y 0,4**
(el 1.º de "corazon partio" tiene 0,072), así que mostrarlo como "% de coincidencia" se ve bajo. Sugerencia
para `SimilarityMeter`: mostrarlo **relativo al 1.º resultado** (`score / results[0].score`) o como barra sin número.

## 8. Implementado en F6

Todo lo de §1 (`snippet`), §4 (`noMatch`/`message`, hasta `topK`/`relatedK`), §5 y §6 ya responde en el backend
(`docker compose up -d api`; puerto `API_HOST_PORT`, por defecto 8000). Pendiente del front: `HttpMusicRepository`
en `src/services/` usando `VITE_API_BASE_URL`. §2 (`model=embed`) llega en la F8 y §3 (`/api/search/audio`) en la F7.

## 9. Sin cambios

 `score` ∈ [0,1] (ahora ∈ (0,1] en `results`), CORS para `http://localhost:5173`.
