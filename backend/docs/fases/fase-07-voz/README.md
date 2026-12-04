# Fase 07 — Búsqueda por voz (bono)

> Flujo de datos de la fase (con el preview de *De Música Ligera* del audio a la respuesta): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-04 · Rama: `feature/voz` · Commit: ver `git log` de la rama

## 1. Qué se hizo
- **Objetivo:** buscar una canción a partir de un **fragmento de audio** con reconocimiento de voz previo, por la misma búsqueda TF-IDF de la F6.
- **Requisito del PDF que cubre:** **B5 (+1)**, búsqueda tomando como entrada un fragmento de canción vía speech recognition.
- **Contrato:** [`docs/contract-proposal.md`](../../contract-proposal.md) §3 (`POST /api/search/audio`), que ahora documenta también los errores y los campos de `meta`.
- **Ideas del equipo:** ruta `/api/search/audio` y modelo `small` (Alan); registro con `origin=voice` + `transcription`, 503 si el modelo no carga y el arreglo `av<14` (Katsuro). Ver §2.

| Archivo | Para qué |
|---|---|
| `app/speech/whisper.py` | `WhisperTranscriber`: bytes → `Transcription` (faster-whisper, CPU int8, decodifica en memoria); `pick_language` |
| `app/domain/models.py`, `app/domain/ports.py` | `Transcription`, puerto `Transcriber`, `SearchLogEntry.transcription` |
| `app/api/main.py` | `POST /api/search/audio`; `create_app(..., transcriber)`; `load_transcriber(env)` (`WHISPER_MODEL`, `WHISPER_VAD`) |
| `app/infra/search_log.py` | guarda `transcription` |
| `app/benchmarks/voice.py` + `cli voice-eval` | la medición: previews de iTunes → Whisper → búsqueda → puesto |
| `experiments/configs/voice-previews.yaml` | configuración de la medición (seed 42, 5 configuraciones) |
| `docker-compose.yml` | `HF_HOME=/workspace/models/hf` (caché de los modelos), `WHISPER_MODEL`, `WHISPER_VAD`, `start_period` del healthcheck |
| `requirements.in/.txt` | `faster-whisper 1.2.1`, `av 13.1.0` (fijado `<14`), `python-multipart` |
| `.claude/skills/verify-backend/` (local) | `voice`, `voice-song`, `voice-webm`; `log` con la transcripción; feature `voice.md` |

**Ruta**

| | |
|---|---|
| Petición | `POST /api/search/audio`, `multipart/form-data`: `file` (≤ 10 MB) + `topK` (1–50), `relatedK` (0–10), `genre` (opcional, incl. `all`) |
| Respuesta 200 | el `SearchResponse` de `/api/search` + `transcription` + `meta.transcriber`, `meta.language`, `meta.transcribeMs`, `meta.audioSeconds` |
| No entendió nada | 200 con `transcription: ""`, `results: []`, `meta.noMatch` |
| Errores | vacío 400 · > 10 MB 413 · no es audio 422 · género desconocido 422 (antes de transcribir) · campos inválidos 422 · Whisper no cargado 503 |
| `/api/health` | nuevo campo `voice`: `"whisper-small"` o `null` |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| **`small`** por defecto (`WHISPER_MODEL`) | `base` (Katsuro) | medido: top 1 **80,0 %** vs 71,7 %; en los mismos 60 fragmentos `small` acierta 6 que `base` falla y `base` 1 que `small` falla. Cuesta ≈ 2× tiempo (9,8 vs 4,3 s por 30 s); `base` queda disponible con `WHISPER_MODEL=base` |
| **Sin** filtro de silencios (`WHISPER_VAD=0`) | `vad_filter=True` (Alan y Katsuro) | medido: con música de fondo el VAD recorta el canto → **52–58 % de fragmentos vacíos** y top 1 de 30–35 % |
| Idioma elegido entre **es / en** (`detect_language` + `pick_language`) | dejar que Whisper elija entre ~100 idiomas | medido con `small`: top 1 80,0 % vs 76,7 %, idioma correcto 88 % vs 85 %, y más rápido (9,8 vs 11,9 s) |
| Audio decodificado en memoria (PyAV → 16 kHz) | archivo temporal (Alan, Katsuro) | faster-whisper acepta el arreglo directamente; no hay temporales que limpiar |
| `av<14` | `av` más nuevo | reproducido: con `av 19` faster-whisper 1.2.1 falla al abrir los `.m4a` (`metadata_errors`), el formato de los previews de iTunes (hallazgo de Katsuro) |
| Modelo cargado al arrancar; si no carga, la API arranca sin voz (503) | cargarlo en la primera petición (Alan) | la primera búsqueda por voz no paga 1–45 s de carga; un fallo de Whisper no tumba la búsqueda por texto |
| Transcriptor inyectado en `create_app` (puerto `Transcriber`) | `monkeypatch` del módulo (Katsuro) | los tests usan un transcriptor falso sin tocar módulos; el resto de la API es igual que en la F6 |
| Género validado **antes** de transcribir | después | un 422 no cuesta 10 s de CPU |
| Límite de 10 MB → 413 | sin límite (Alan, Katsuro) | 30 s de webm/opus son ≈ 0,5 MB y un m4a ≈ 1 MB: 10 MB sobra y evita subir archivos enormes |
| `origin=voice` + `transcription` en `search_log` | no registrar (Alan) | auditoría de qué se entendió y con qué latencia |

## 3. Diagrama
![pipeline](img/pipeline.svg)

<sub>Fuente editable: [`img/pipeline.mmd`](img/pipeline.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

## 4. Cómo se probó
**Tests (TDD): rojo → verde.** Rojo: `No module named 'app.speech'`, `No module named 'app.benchmarks.voice'`, `cannot import name 'MAX_AUDIO_BYTES'` ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)); después, `cannot import name 'load_transcriber'`. Verde: **244/244** ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)) + **2/2 con Whisper real** (`-m voice`, [`evidencia/pytest-voice.txt`](evidencia/pytest-voice.txt)) + **6/6 corpus** ([`evidencia/pytest-corpus.txt`](evidencia/pytest-corpus.txt)).

| Test | Qué garantiza |
|---|---|
| `test_api_audio.py` (18) | contrato + `transcription` + `meta`; **mismo resultado que escribir la transcripción**; `topK`/`relatedK`/`genre`; registro `voice` + transcripción (y `text` sin ella); vacío 400; 413; ilegible 422; género 422; campos inválidos 422; sin `file` 422; sin transcriptor 503 y el texto sigue andando; `health.voice`; `load_transcriber` desde el entorno y modelo que no carga → sin voz |
| `test_speech.py` (3 + 2 `-m voice`) | `pick_language`; Whisper real: silencio → texto vacío y 1 s; un `.m4a` real de iTunes se decodifica (regresión de `av`) |
| `test_voice_eval.py` (3) | muestra balanceada y reproducible; puesto de la canción con la transcripción; resumen (top 1/10, idioma, vacías, media ± desv.) |
| `test_search_log.py` (+1, integración) | una búsqueda por voz guarda `origin=voice` y `transcription` |
| `test_api.py` (cambio) | `/api/health` ahora incluye `voice` |

**Medición: ¿encuentra la canción a partir de un fragmento real?** (`python -m app.cli voice-eval experiments/configs/voice-previews.yaml`, [`evidencia/voice-eval-log.txt`](evidencia/voice-eval-log.txt), casos en [`voice-eval-casos.csv`](evidencia/voice-eval-casos.csv))

60 previews de iTunes (30 s **con la música**; seed 42; 20 por género; 16 en español, 44 en inglés). Cada fragmento → Whisper → búsqueda → puesto de la canción de la que salió.

| Configuración | Top 1 | Top 10 | MRR | Idioma ok | Vacías | Tiempo por fragmento |
|---|---|---|---|---|---|---|
| base · vad no · es/en | 71,7 % | 80,0 % | 0,736 | 95,0 % | 3,3 % | 4,29 ± 3,64 s |
| base · vad sí · es/en | 30,0 % | 30,0 % | 0,301 | 41,7 % | 58,3 % | 1,28 ± 0,90 s |
| **small · vad no · es/en** (elegida) | **80,0 %** | **81,7 %** | **0,809** | 88,3 % | 11,7 % | 9,83 ± 8,77 s |
| small · vad sí · es/en | 35,0 % | 40,0 % | 0,372 | 48,3 % | 51,7 % | 3,80 ± 5,03 s |
| small · vad no · idioma libre | 76,7 % | 78,3 % | 0,776 | 85,0 % | 13,3 % | 11,89 ± 12,25 s |

Por idioma (`small · vad no · es/en`): español 87,5 % top 1 (14/16), inglés 77,3 % (34/44).

**Qué hay detrás de los números**
- Las 7 vacías de `small` son 6 previews de electrónica y 1 de hip hop que caen en una parte **instrumental** (con `base` tampoco aparecían, salvo 2). `small` dice "no oigo voz" en vez de inventar.
- Fallos con texto: Whisper escribió `"Music"` (no hay voz) o un fragmento corto de coro que comparten muchas canciones (*Harder*, puesto 218; *Do I Wanna Know?*, 26).
- La desviación grande del tiempo viene de los fragmentos sin voz o de rap muy rápido: Whisper reintenta con más temperatura (hasta 37 s en *Así Es Que Va a Sonar*). Con un audio de **10 s** grabado desde el navegador, la búsqueda tardó **3,9 s**.
- No se midió WER: no se sabe qué parte exacta de la letra suena en esos 30 s.

**Por la API real** (skill `verify-backend`, contenedor `api` con `whisper-small`):

| Prueba | Resultado |
|---|---|
| `voice-song "De Música Ligera"` (m4a de iTunes, 30 s) | transcripción *"Las trampas del amor De aquel amor De música ligera…"* (es, 4,1 s) → **1.º De Música Ligera** (0,4328) ([json](evidencia/voice-song-de-musica-ligera.json)) |
| `voice-webm "Only You" 10` (webm/opus como `MediaRecorder`) | *"We know we're broken but it's alright…"* (en, 3,9 s) → **1.º Only You** (0,3086) ([json](evidencia/voice-webm-only-you.json)) |
| errores | vacío 400 · yaml 422 · 11 MB 413 · `genre=pop` 422 · `topK=0` 422 · sin `file` 422 ([txt](evidencia/errores-audio.txt)) |
| `search_log` | filas con `origin=voice`, la transcripción y ≈ 4 000 ms ([txt](evidencia/search-log.txt)) |

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | 42 (60 previews, 20 por género) |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim), faster-whisper 1.2.1 · ctranslate2 4.9.1 · av 13.1.0, CPU int8, beam 5 |
| Repeticiones | 1 transcripción por fragmento × 60 fragmentos por configuración (media ± desv. sobre los 60) |
| Comando | `docker compose run --rm search-service python -m app.cli voice-eval experiments/configs/voice-previews.yaml` |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python |
|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 |

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| TDD rojo | ![](img/00-pytest-rojo.png) |
| Verde: suite 244 · Whisper real 2 · corpus 6 | ![](img/01-pytest-verde.png) |
| `voice-eval` (60 previews) | ![](img/02-voice-eval.png) |
| Gráfica de la medición | ![](img/voice-eval.png) |
| Búsqueda por voz con el m4a de iTunes | ![](img/03-voice-song-m4a.png) |
| Búsqueda por voz con webm (navegador) | ![](img/04-voice-webm.png) |
| Errores | ![](img/05-errores.png) |
| `search_log` con `origin=voice` | ![](img/06-search-log.png) |
| Front con la API real: búsqueda por texto | ![](img/07-front-texto.png) |
| Front: "Buscar con este fragmento" (preview de iTunes que suena) | ![](img/08-front-fragmento-transcribiendo.png) |
| Front: resultados del fragmento (5,6 s) | ![](img/09-front-fragmento-resultado.png) |
| Front: micrófono (Chromium con el preview como micrófono, 5,0 s) | ![](img/10-front-microfono.png) |
| Front: palabras en vivo en el buscador + contador mientras se graba | ![](img/11-front-palabras-en-vivo.png) |

## 6. Cómo probarlo tú
Desde `backend/`:
```bash
# 1. Levantar (la primera vez descarga whisper-small, ≈ 480 MB, a models/hf)
.claude/skills/verify-backend/scripts/verify-backend.sh launch
.claude/skills/verify-backend/scripts/verify-backend.sh doctor
# → "doctor: OK · voz: whisper-small"

# 2a. Desde el navegador: http://localhost:8010/docs → POST /api/search/audio → Try it out → sube un audio → Execute

# 2b. Con tu voz (Linux): canta o di un verso de una canción del catálogo
arecord -d 8 -f cd mi-voz.wav
curl -s -F "file=@mi-voz.wav" localhost:8010/api/search/audio | python3 -m json.tool | head -30
# → "transcription": "...", y la canción en results

# 2c. Con fragmentos reales de canciones
.claude/skills/verify-backend/scripts/verify-backend.sh voice-song "De Música Ligera"
# → transcripción en español y "1. [0.43..] De Música Ligera — Soda Stereo"
.claude/skills/verify-backend/scripts/verify-backend.sh voice-webm "Only You" 10
.claude/skills/verify-backend/scripts/verify-backend.sh log
# → filas con origin = voice y su transcription

# 3. Tests
docker compose run --rm search-service pytest -q            # → 244 passed
docker compose run --rm search-service pytest -q -m voice   # → 2 passed (Whisper real)

# 4. Repetir la medición (≈ 30 min en esta PC)
docker compose run --rm search-service python -m app.cli voice-eval experiments/configs/voice-previews.yaml
```

## 7. Blast radius y pendientes
- **Hecho del que depende que esto sea seguro:** que el texto transcrito entre a **la misma** búsqueda de la F6. Probado: `test_audio_search_gives_the_same_results_as_typing_the_transcription` y, en la API real, 60 fragmentos medidos por el mismo `SearchService`. La búsqueda por texto no cambió (los 36 tests de contrato y los 6 de corpus siguen verdes); si Whisper no carga, el texto sigue funcionando (test del 503).
- **Qué podría romper:**
  - Subir `av` a ≥ 14 rompe los `.m4a` (cubierto por `pytest -m voice`).
  - La primera arrancada descarga el modelo; sin red, la API queda con `voice: null` (503). En esta PC el modelo ya estaba en `models/hf` cuando se probó la skill: **la descarga en el arranque de `api` no se probó** (sí dentro de `voice-eval`, 45,6 s).
  - CPU: una transcripción ocupa varios núcleos durante segundos; dos búsquedas por voz a la vez se hacen esperar.
- **Pendientes:**
  - Front conectado (fuera de `backend/`, pedido por el usuario): `HttpMusicRepository`, micrófono con `MediaRecorder` → `/api/search/audio` y botón "Buscar con este fragmento" en el reproductor (descarga el preview de iTunes; el CDN de Apple permite CORS). Probado en Chromium: fragmento → *De Música Ligera* 1.ª en 5,6 s; micrófono → 1.ª en 5,0 s. Queda del dueño del front: la portada (`HomePage`, `HomeHero`) sigue con canciones mock, el texto del menú dice "embeddings · datos mock", y los porcentajes muestran el coseno crudo (propuesta §7).
  - Mientras se graba, el buscador muestra en vivo lo que oye el navegador (Web Speech API, Chrome/Edge, `es-ES`) y un contador `0:07 / 0:30`; a los 30 s se corta solo. Es solo una guía para saber cuándo parar: al detener, la búsqueda usa la transcripción de Whisper, que reemplaza ese texto. En la prueba automática el reconocimiento del navegador es simulado (Chromium sin interfaz no tiene el servicio de Google); en Firefox no hay palabras en vivo, solo el contador.
  - El micrófono solo funciona en `http://localhost` o `https` (el navegador no da micrófono en `http://192.168.x.x`).
  - Posible mejora (no hecha): descartar transcripciones de relleno como `"Music"`, y bajar los reintentos de temperatura para acotar los fragmentos lentos. Medir antes de cambiar.
  - Comparar en F9 con audios cantados o hablados por ustedes (sin música), y calcular WER ahí.
