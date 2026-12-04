# Pipeline — Fase 07: Búsqueda por voz

> Cómo viaja un fragmento de audio desde el front hasta la respuesta y la fila de `search_log`. Bitácora (pruebas, medición, capturas): [README.md](README.md)

## Vista general
![pipeline](img/pipeline.svg)

<sub>Fuente editable: [`img/pipeline.mmd`](img/pipeline.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

**Ejemplo que se sigue en todo el documento:** el preview de iTunes de *De Música Ligera* (Soda Stereo), 30 s de m4a con la música ([`evidencia/voice-song-de-musica-ligera.json`](evidencia/voice-song-de-musica-ligera.json)).

## Pasos

### 0. Arranque (una vez)
- **Implementado en:** [`app/api/main.py`](../../../search-service/app/api/main.py) → `create_default_app()` → `load_transcriber(os.environ)`
- **Entrada:** `WHISPER_MODEL` (por defecto `small`; `off` = sin voz), `WHISPER_VAD` (por defecto `0`), `HF_HOME=/workspace/models/hf`.
- **Salida:** `WhisperTranscriber("small", vad_filter=False, languages=("es","en"))` en memoria, o `None` si no carga (la API arranca igual; `/api/search/audio` → 503).

### 1. Recepción y validación
- **Implementado en:** `main.py` → `search_audio()`
- **Reglas, en este orden:** sin transcriptor → 503 · archivo vacío → 400 · más de 10 MB → 413 · `topK`/`relatedK` fuera de rango → 422 · género desconocido → 422 (**antes** de transcribir, para no gastar CPU).
- **Ejemplo:** `file=clip.m4a` (1,1 MB), `topK=10`, `relatedK=3`.

### 2. Transcripción
- **Implementado en:** [`app/speech/whisper.py`](../../../search-service/app/speech/whisper.py) → `WhisperTranscriber.transcribe()`
- **Qué hace:**
  1. Decodifica el audio **en memoria** con PyAV a 16 kHz mono (`decode_audio(BytesIO)`). Si no es audio → `ValueError` → 422.
  2. `detect_language` da la probabilidad de cada idioma; `pick_language` se queda con el más probable entre **es** y **en**.
  3. `transcribe(samples, language, vad_filter=False, beam_size=5)` y une los segmentos.
- **Salida:** `Transcription(text, language, duration_s)`; `language = None` si no hubo texto.
- **Ejemplo real:**
  ```
  clip.m4a (29,98 s) → es → "Las trampas del amor De aquel amor De música ligera Nada nos vibra Nada más queda"   (4,1 s)
  ```

### 3. Búsqueda (la de la F6, sin cambios)
- **Implementado en:** `main.py` → `run(SearchRequest(query=texto…), origin="voice", transcription=texto)` → `SearchService.search()`
- El texto se corta a 500 caracteres (el límite de la búsqueda por texto). Si está vacío, la búsqueda da `noMatch`.
- **Ejemplo real:** 1.º *De Música Ligera* (0,4328), 2.º *Mariposa Traicionera* (0,0516), 3.º *Corazón Delator* (0,0498); las recomendaciones de la 1.ª: *Coral*, *El Ritmo de Tus Ojos*, *Nada Personal*.

### 4. Respuesta
- **Implementado en:** `contract.py` → `search_response()` + campos de voz en `main.py`
- Igual que `/api/search` más:
  ```json
  "transcription": "Las trampas del amor De aquel amor De música ligera …",
  "meta": {"model": "tfidf-cosine · título α=0.9", "tookMs": 34.46, "candidates": 2100,
           "transcriber": "whisper-small", "language": "es", "transcribeMs": 4115.76, "audioSeconds": 29.98}
  ```

### 5. Registro
- **Implementado en:** `PostgresSearchLog.record()` con `SearchLogEntry(origin="voice", transcription=…)`
- `latency_ms` cuenta desde que empieza la transcripción hasta el final de la búsqueda.
- **Ejemplo real** ([`evidencia/search-log.txt`](evidencia/search-log.txt)):
  ```
  1918 | Las trampas del amor De aquel amor De mú | voice | Las trampas del amor De aquel amor De mú | 4150.3 | {2015,1758,2013}
  ```

## Dónde queda guardado cada resultado
| Resultado | Ubicación | ¿En git? | Cómo se regenera |
|---|---|---|---|
| Modelos de Whisper | `models/hf/` | no | se descargan solos al cargar el modelo |
| Previews de la medición | `data/raw/previews/*.m4a` | no | `voice-eval` los descarga si faltan |
| Resultados de la medición | `experiments/results/voice-previews/<fecha>/` | no | `python -m app.cli voice-eval experiments/configs/voice-previews.yaml` |
| Búsquedas por voz | tabla `search_log` (`origin=voice`) | no | cada búsqueda |

## Comandos
```bash
# API con voz
docker compose up -d api                      # WHISPER_MODEL=small por defecto
curl -s -F "file=@mi-voz.wav" -F topK=5 localhost:8010/api/search/audio

# Medición
docker compose run --rm search-service python -m app.cli voice-eval experiments/configs/voice-previews.yaml

# Tests con Whisper real
docker compose run --rm search-service pytest -q -m voice
```
