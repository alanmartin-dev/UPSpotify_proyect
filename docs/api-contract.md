# Contrato de API — recomendación musical

El frontend habla con el backend para cargar el catálogo de Inicio y buscar
recomendaciones. El catálogo de Inicio requiere el backend real.

## Catálogo para Inicio

```
GET /api/catalog?limit=11
```

### Respuesta `200 OK`

```json
{
  "tracks": [
    {
      "id": "42",
      "title": "Canción del catálogo",
      "artist": "Artista",
      "previewUrl": null,
      "durationMs": 0,
      "genres": ["rock"]
    }
  ],
  "total": 2345
}
```

`tracks` contiene metadatos reales de las canciones cargadas en el backend,
usando el mismo formato que `track` en las respuestas de búsqueda. `limit`
acepta valores de 1 a 50 y por defecto devuelve 11.

## Buscar recomendaciones

```
GET /api/search?q=<consulta>&topK=10&relatedK=3
```

Alternativa equivalente si la consulta es larga:

```
POST /api/search
Content-Type: application/json

{ "query": "chill para estudiar", "topK": 10, "relatedK": 3 }
```

### Respuesta `200 OK`

```json
{
  "query": "chill para estudiar",
  "results": [
    {
      "track": {
        "id": "track-36",
        "title": "Cielo roto",
        "artist": "Eclipse",
        "album": "Fractura",
        "coverUrl": "https://cdn.example.com/covers/track-36.jpg",
        "previewUrl": "https://cdn.example.com/previews/track-36.mp3",
        "durationMs": 256000,
        "genres": ["rock", "alternative"],
        "year": 2022,
        "externalUrl": "https://example.com/track-36"
      },
      "score": 0.98
    }
  ],
  "related": {
    "track-36": [
      {
        "track": {
          "id": "track-12",
          "title": "Golden Hour",
          "artist": "Mila Rae",
          "album": "Honey Light",
          "coverUrl": "https://cdn.example.com/covers/track-12.jpg",
          "previewUrl": "https://cdn.example.com/previews/track-12.mp3",
          "durationMs": 208000,
          "genres": ["indie folk", "acústico"],
          "year": 2023
        },
        "score": 0.93
      }
    ]
  },
  "meta": {
    "model": "cosine-similarity · all-MiniLM-L6-v2",
    "tookMs": 413,
    "candidates": 4021
  }
}
```

## Reglas

- `results` debe tener **exactamente `topK`** elementos (10), ordenados por `score` descendente.
- `related[trackId]` debe tener **exactamente `relatedK`** elementos (3) por cada resultado.
- Las canciones de `related` **no pueden estar en `results`**.
- Se recomienda además que una canción no se repita entre distintos grupos de `related`.
- `score` es la similitud coseno **normalizada a `[0, 1]`**.
- `previewUrl` es obligatorio para reproducir. Si es `null`, la fila se muestra pero no suena.
- `coverUrl` es opcional: si falta, el front genera un gradiente a partir del `id`.

## Fuente de audio sugerida

El player necesita una URL reproducible; los metadatos solos no alcanzan.

| Fuente | Ventaja | Consideración |
|---|---|---|
| iTunes Search API | Sin API key, artwork + previews de 30 s | Ideal para demo |
| Jamendo API | Tracks completos con licencia CC | Requiere `client_id` |
| Deezer | Previews de 30 s y buen metadata | Conviene proxear por CORS |

El backend puede guardar solo el embedding + metadata y resolver el `previewUrl`
contra uno de estos servicios. El frontend no necesita saber cuál.

## CORS

El frontend corre en `http://localhost:5173`. Habilitar el origen del frontend (o `*`
en desarrollo) en el backend.
