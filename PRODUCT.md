# PRODUCT — UPSpotify

## Qué es

Frontend de un recomendador musical basado en **similitud coseno**. El usuario
describe lo que quiere escuchar en lenguaje natural y la app devuelve las **10
canciones más similares**; cada resultado se puede desplegar para ver **3
recomendaciones adicionales** que no forman parte del top-10.

El producto es hoy un **prototipo funcional con datos mock**. El backend de
recomendación todavía no existe: el front ya habla con una interfaz
(`MusicRepository`) para que conectarlo sea cambiar una sola pieza.

## Usuarios

- Personas que quieren descubrir música sin saber qué buscar exactamente.
- Estudiantes y docentes que evalúan el modelo de recomendación (proyecto de ML).
- El propio equipo, que necesita ver el comportamiento del ranking con datos
  realistas antes de tener backend.

## Superficies y modos

| Superficie | Ruta | Modo | Objetivo del usuario |
|---|---|---|---|
| Home | `/` | Operate (con un guiño Persuade) | Entender qué hace la app y lanzar una consulta |
| Resultados | `/search?q=...` | Operate | Comparar los 10 resultados y explorar sus similares |
| Biblioteca | `/library` | Operate | Reproducir y gestionar sus favoritos |
| Reproductor | barra persistente | Operate | Escuchar sin perder la navegación |

No hay landing pública por ahora. Si se construye, será una superficie aparte y
se regirá por `taste-skill` completo (ver `AGENTS.md`).

## Jobs to be done

1. **"Quiero música para este momento"** → escribo un mood y escucho.
2. **"¿Qué se parece a esto?"** → reviso el top-10 y sus relacionados.
3. **"No quiero perder lo que me gustó"** → guardo favoritos.
4. **"Quiero entender por qué me recomienda esto"** → veo el % de similitud, el
   modelo y el tiempo de respuesta.

## Restricciones

- **10 resultados + 3 relacionados por resultado.** Los relacionados no pueden
  repetirse dentro del top-10.
- `score` es similitud coseno **normalizada a [0, 1]**.
- `previewUrl` puede ser `null`: la canción se muestra pero no suena. La UI debe
  decirlo, no fingir que reproduce.
- `coverUrl` es opcional: si falta o falla, se genera un gradiente local.
- Sin backend, `MockMusicRepository` simula latencia y ranking.
- El audio de demo son previews públicos de SoundHelix.
- El reconocimiento de voz usa la Web Speech API (Chrome/Edge); en otros
  navegadores el botón se deshabilita.

## No objetivos

- No es un clon de Spotify ni un servicio de streaming.
- No hay cuentas, playlists colaborativas ni recomendación en tiempo real.
- No se descargan canciones: solo se reproducen previews.

## Estado

Prototipo visual y funcional completo (Home, Resultados, Biblioteca, player,
voz, favoritos). Pendiente: pulido visual/motion (fases B–D de `AGENTS.md`) y
conexión al backend real.
