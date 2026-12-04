# UPSpotify

Prototipo de frontend para un recomendador musical con **similitud coseno**.
El usuario describe lo que quiere escuchar y la app muestra las **10 canciones más
parecidas**; cada resultado se puede desplegar para ver **3 recomendaciones extra**
que no forman parte del top-10.

## Stack

- React 19 + TypeScript + Vite
- Tailwind CSS v4 (tokens en `src/index.css`)
- TanStack Query (estado del servidor)
- Zustand (reproductor + favoritos)
- React Router
- lucide-react (íconos)

## Correr el proyecto

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # build de producción
npm run typecheck
```

### Con Docker

Solo el front (con los datos mock):

```bash
cd frontend
docker build -t upspotify-web:dev .
docker run --rm -p 5173:80 upspotify-web:dev   # http://localhost:5173
```

Front + API + base de datos (nginx pasa `/api` al contenedor de la API):

```bash
cd backend
docker compose up -d --build web               # http://localhost:5173
```

## Qué incluye

- **Home** con búsqueda grande, sugerencias, búsquedas recientes y catálogo destacado.
- **Resultados** (`/search?q=...`): 10 filas con porcentaje y barra de similitud;
  cada fila expande sus 3 recomendaciones relacionadas.
- **Reproductor persistente**: play/pausa, anterior/siguiente, progreso, volumen y cola.
  Sigue sonando al navegar entre páginas.
- **Favoritos** (`/library`) persistidos en `localStorage`.
- **Búsqueda por voz** con la Web Speech API (Chrome/Edge). Si el navegador no la
  soporta, el botón queda deshabilitado con un tooltip.
- Estados de carga (skeletons), error con reintento y vacío.
- Responsive (móvil, tablet y desktop) y respeto por `prefers-reduced-motion`.

## Datos de demostración

`src/services/mock/` contiene un catálogo de 40 canciones con previews públicos de
[SoundHelix](https://www.soundhelix.com/). Las portadas se generan como gradientes
determinísticos a partir del id, así no dependen de imágenes externas.

El mock simula latencia y garantiza que las 3 relacionadas de cada resultado no se
repitan entre grupos ni aparezcan en el top-10.

