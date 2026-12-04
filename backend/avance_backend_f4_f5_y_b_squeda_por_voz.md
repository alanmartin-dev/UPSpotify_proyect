# Avance del Backend: Motor Dual TF-IDF + K-Means (F4), API REST (F5) y Búsqueda por Voz

**Rama:** `back/motor-busqueda-api`  
**Servicio:** `search-service` (FastAPI + SQLAlchemy/PostgreSQL + Faster-Whisper)

---

## 1. Fase 4 — Motor Dual TF-IDF + Recomendación con K-Means

Se implementó el motor de recuperación y recomendación en `search-service/app/retrieval/`:

- **Separación de índices TF-IDF:**
  - **Índice de búsqueda:** incorpora título, artista, letra y bigramas (`add_bigrams`), aplicando filtro `score > 0` para evitar coincidencias irrelevantes o resultados con puntaje cero ante consultas sin coincidencia.
  - **Índice lírico para recomendación:** construido sobre contenido lírico/temático sin sesgar por el nombre del artista.
- **Agrupamiento con K-Means (`k = 9`):**
  - Se asignan clústeres líricos a las canciones para generar el **Top 3 de recomendaciones** por canción, priorizando variedad de artistas y excluyendo del Top 3 los resultados ya presentes en el Top principal o la propia canción consultada.
- **Pruebas unitarias y de bloques (`tests/test_busqueda_y_bloques.py`):**
  - Verificación de consultas sin falsos positivos, coincidencia estricta, exclusión de recomendados duplicados, control de repetición por artista, generación de *snippets* y manejo de idioma desconocido.

---

## 2. Fase 5 — Servicio REST con FastAPI, Persistencia y Pruebas HTTP

Se expuso el servicio HTTP en `search-service/app/main.py` y `search-service/app/schemas.py`:

- **Endpoints implementados:**
  - `GET /health`: estado del servicio, cantidad de canciones cargadas, número de clústeres y tamaño de los vocabularios de búsqueda y recomendación.
  - `GET /genres`: listado de géneros disponibles y conteo de canciones por género.
  - `GET /search`: búsqueda por texto (`q`), filtro opcional por género (`electronic`, `hiphop`, `rock`, `all`, insensible a mayúsculas/minúsculas), límite `top_k` (`1..50`) y trazabilidad de `origin`.
  - `GET /songs/{song_id}`: detalle completo de la canción, su `cluster_id` y su Top 3 de recomendaciones (con respuesta `404` si el ID no existe).
- **CORS y auditoría en PostgreSQL (`search_log`):**
  - Configuración de `CORSMiddleware` para permitir el consumo desde el frontend (`GET`, `POST`, `OPTIONS`).
  - Registro seguro en `search_log` mediante `_log_search_safe` (consulta original, consulta normalizada, modelo `tfidf_dual+kmeans_k9`, `origin`, `transcription`, `latency_ms` y `top_ids`), sin interrumpir la búsqueda si ocurre un fallo de base de datos.
- **Pruebas automatizadas de API (`tests/test_api_fastapi.py`):**
  - Pruebas con `TestClient` sobre un mini-catálogo determinista en memoria (`200`, `404`, `422`, filtros por género, exclusión de recomendados, consultas vacías/inexistentes, *fallback* de `origin` y cabeceras CORS).
  - Prueba de integración real contra PostgreSQL verificando escritura en `search_log` y limpiando automáticamente su fila temporal.

---

## 3. Reto Extra — Búsqueda de Canciones por Audio (Speech-to-Text)

Para cumplir con la bonificación de buscar canciones a partir de un fragmento de audio usando reconocimiento de voz previo:

- **Módulo STT (`search-service/app/nlp/speech.py`):**
  - Implementación de `SpeechTranscriber` con `faster-whisper` (`device="cpu"`, `compute_type="int8"`).
  - Procesa bytes de audio en un archivo temporal respetando su extensión (`.m4a`, `.wav`, `.mp3`, `.ogg`, `.webm`), transcribe con `vad_filter=True` y elimina el temporal en un bloque `finally`.
- **Endpoint `POST /search/voice`:**
  - Recibe `file` (`multipart/form-data`), `genre` opcional y `top_k` opcional.
  - Valida archivo vacío (`400`), género inválido (`422`) y disponibilidad del transductor (`503`).
  - Transcribe el fragmento de audio, ejecuta `SearchEngine.search(...)` sobre la transcripción y registra en `search_log` con `origin="voice"` y el texto en `transcription`.
- **Pruebas del endpoint de voz (`tests/test_busqueda_voz.py`):**
  - Pruebas autocontenidas con `TestClient` y transductor simulado para validar respuesta `200`, registro de `origin="voice"` y `transcription`, y rechazo `400` con archivo vacío.

---

## 4. Correcciones y Problemas Resueltos

1. **Error de sintaxis en PowerShell (`||` y `grep`):**
   - Al ejecutar comandos pensados para Git Bash dentro de PowerShell, `||` fallaba como separador inválido. Se ajustaron los comandos de actualización de dependencias a sintaxis nativa de PowerShell.
2. **Ruta incorrecta al probar `POST /search/voice` con `curl.exe`:**
   - Al invocar `curl.exe` desde `backend/` apuntando a `.\recording.m4a`, devolvía `curl: (26) Failed to open/read local data`. Se corrigió la ruta a `.\search-service\recording.m4a` para la prueba manual (manteniendo el audio fuera del repositorio).
3. **Incompatibilidad de versiones entre `av` (PyAV) y `faster-whisper`:**
   - Al decodificar `.m4a` en `POST /search/voice`, `faster_whisper/audio.py` lanzaba `TypeError: open() got an unexpected keyword argument 'metadata_errors'` por cambios en versiones recientes de `av`.
   - **Solución:** se fijó `av<14` en `requirements.txt` / `requirements.in` y se reconstruyó la imagen Docker de `search-service`, obteniendo respuestas `200 OK` y transcripción persistida correctamente en `search_log`.
4. **Bloqueo en test de voz al ejecutar `lifespan`:**
   - El test de voz se quedaba esperando al iniciar el `lifespan` real e intentar inicializar el modelo de Faster-Whisper.
   - **Solución:** se aplicó `monkeypatch` sobre `SpeechTranscriber` en la *fixture* del test, logrando una ejecución rápida (`~2.4s`) y determinista.