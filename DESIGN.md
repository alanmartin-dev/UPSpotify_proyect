# DESIGN — UPSpotify

**Fuente única de verdad visual.** Si este documento discrepa con
`design-system/upspotify/MASTER.md`, manda este archivo. El MASTER es un *input*
generado por `ui-ux-pro-max`; aquí se filtran sus recomendaciones y se documenta
por qué se descartan las que chocan con decisiones ya aprobadas.

- Producto: ver `PRODUCT.md`.
- Orden de skills: ver `AGENTS.md`.
- Implementación de tokens: `src/index.css` (`@theme`).

---

## 1. Principios

1. **La tarea manda.** Es una app *Operate*: escanear, comparar, reproducir.
   La expresión visual vive en detalles precisos, no en bloques de marketing.
2. **Un solo sistema.** Ningún componente inventa colores, radios, sombras ni
   curvas. Si falta un token, se añade aquí y en `@theme`, no inline.
3. **El contenido es la estrella.** Las portadas generan el color de acento
   local; la interfaz es el marco, no el protagonista.
4. **Honestidad de estado.** Nunca mostrar "sonando" si no hay audio; nunca
   mostrar una portada rota. Los estados vacíos explican qué hacer.
5. **Movimiento con propósito.** Nada anima por decorar. Toda animación explica
   un cambio de estado o jerarquiza una entrada.

---

## 2. Color

Base nocturna azul-grafito con una paleta fría de cinco pasos, tomada de
`referencias/nuevos_colores.jpeg`. El ambiente es calmado, introspectivo y
acogedor: el color no grita, la jerarquía la hace la tipografía. El periwinkle
`accent` es el color de acción; los favoritos usan el mismo tono pero siempre
con relleno de corazón, nunca solo color.

| Token Tailwind | Hex | Uso |
|---|---|---|
| `ink` | `#0B1320` | Fondo global |
| `surface` | `#111C2C` | Sidebar, tarjetas, panel derecho |
| `elevated` | `#1C2A3D` | Hover, filas activas, superficies elevadas |
| `line` | `#334155` | Bordes y separadores |
| `accent` | `#C7D2FE` | Play, enlaces, foco, similitud |
| `accent-strong` | `#94A3B8` | Extremo profundo del gradiente y texto secundario |
| `accent-soft` | `#E2E8F0` | Extremo claro del gradiente |
| `highlight` | `#E2E8F0` | Acento claro de marca y titulares |
| `signal` | `#C7D2FE` | Favoritos guardados y su contador; nunca una acción |
| `track` | `#3C4D63` | Pista de barras y sliders |
| `fg` | `#E2E8F0` | Texto principal |
| `muted` | `#94A3B8` | Texto secundario, metadatos |
| `on-accent` | `#0B1320` | Texto sobre gradientes y acciones primarias |
| `danger` | `red-400` (`#F87171`) | Acciones destructivas, solo en estado hover |

**Gradiente de marca:** `linear-gradient(100deg, #E2E8F0, #C7D2FE, #94A3B8)`.
Se usa en el wordmark, el mark y las acciones primarias. El texto sobre el
gradiente usa `on-accent` (`#0B1320`) para conservar contraste en ambos temas.

**Reglas**
- El color nunca es el único indicador de estado: siempre acompaña texto,
  icono o forma. `signal` se reserva para favoritos y nunca comunica una acción.
- Contraste mínimo 4.5:1 para texto normal; 3:1 para texto grande.
- El tema claro conserva el periwinkle y eleva las superficies; `on-accent`
  mantiene contraste en el texto de las acciones con gradiente.
- No introducir otros colores de acción. Las portadas generadas usan recetas
  frías y deterministas definidas en `src/lib/cover.ts`; pueden virar apenas
  hacia lavanda, acero o malva, nunca hacia saturaciones ajenas a la paleta.

---

## 3. Tipografía

| Rol | Fuente | Pesos | Uso |
|---|---|---|---|
| Display | **Manrope** | 600–800 | Marca, H1/H2, títulos de track destacados |
| Acento editorial | **Instrument Serif** (itálica) | 400 | Frases grandes del hero y estados vacíos; nunca en UI ni metadatos |
| UI / cuerpo | **Inter** | 400–600 | Párrafos, listas, controles, metadatos |

Escala (rem):

| Token | Tamaño | Line-height | Uso |
|---|---|---|---|
| `text-xs` | 0.75 | 1.5 | Metadatos, badges |
| `text-sm` | 0.875 | 1.5 | Cuerpo de listas, botones |
| `text-base` | 1 | 1.6 | Párrafos |
| `text-lg` | 1.125 | 1.4 | Título de "Sonando ahora" |
| `text-xl` | 1.25 | 1.3 | H2 de sección |
| `text-2xl` | 1.5 | 1.25 | H1 de página |
| `text-3xl`/`4xl` | 1.875 / 2.25 | 1.1 | H1 del hero (solo desktop) |

**Reglas**
- Números de similitud y duración: `tabular-nums`.
- `tracking` negativo solo en titulares grandes (`-0.035em` máx).
- No usar más de dos pesos por vista.
- Instrument Serif es un acento, no una familia de trabajo: máximo una frase
  por vista y solo en tamaños grandes. Manrope e Inter cargan toda la UI.
- El wordmark usa Manrope 600 con `letter-spacing: 0.2em`, en mayúsculas.
- Los temas oscuro y claro comparten familias y jerarquía tipográfica.

---

## 4. Espaciado, radios y sombras

**Espaciado:** escala Tailwind de 4px (`gap-1`, `p-2`, `space-y-4`…).
Secciones: `space-y-10` en páginas; tarjetas: `p-4` a `p-6`.

| Radio | Uso |
|---|---|
| `rounded-md` | Portadas pequeñas (32–40px) |
| `rounded-lg` | Portadas medianas, inputs |
| `rounded-xl` | Filas, botones, tarjetas |
| `rounded-2xl` | Tarjetas destacadas, hero, panel de portada |
| `rounded-full` | Chips, badges, botones circulares |

**Sombras:** solo dos, ambas derivadas del fondo, nunca negro puro.
- `shadow-lg shadow-accent/15` → botón de acción.
- `shadow-2xl shadow-ink/60` → portada grande del panel derecho y deck del hero.

No usar sombras grises neutras: sobre el navy se ven sucias.

---

## 5. Movimiento

Tokens definidos en `src/index.css` (`@theme`):

```css
--ease-out: cubic-bezier(0.23, 1, 0.32, 1);
--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
```

| Duración | Uso |
|---|---|
| `150ms` | Hover de color, foco, cambios de icono |
| `200ms` | Aparición de play, transición de borde/fondo, cambio de ruta |
| `300ms` | Zoom de portada, expansión de similares |
| `420–520ms` | Entradas (hero, cascada de resultados, barra de similitud) |

Keyframes en `src/index.css`: `hero-in`, `reveal-up`, `route-in`, `meter-in`,
`splash-glow`. El splash usa una línea de tiempo propia en JS (ver §6.1).

**Reglas**
- Entradas usan `ease-out`; salidas, `ease-in` (más cortas).
- Animar `transform` y `opacity`; evitar `height` cuando sea posible (usar
  `grid-template-rows` o `clip-path`).
- Nada de `scale(0)`; partir de `scale(0.96)` como mínimo.
- Nada de bucles decorativos nuevos: la aurora del shell es la única animación
  ambiental permanente. Todo lo demás ocurre una vez o responde a una acción.
- `prefers-reduced-motion` ya está cubierto globalmente en `index.css`; toda
  animación nueva debe respetarlo.
- La fase 3 (`emil-design-eng` / `animate`) es la única que puede añadir
  curvas nuevas. Las existentes deben reutilizarse.

---

## 6. Componentes

Primitivos en `src/components/ui/`. Ningún componente de feature repite clases
de botón, chip o tooltip.

### Splash «UPSweep» (`onboarding/SplashScreen.tsx`)

Ritual de arranque, **una vez por sesión**. No es una landing ni bloquea la app:
`AppRouter` ya está montado debajo desde el primer frame. Duración total ~320ms:
la marca entra mientras el barrido empieza a revelar la app.

- Fase 1 (0–100ms): la cortina de `ink` con halo periwinkle, rejilla al 4.5% y
  viñeta ya está puesta; el logo (octágono + U + nodo + wordmark) entra centrado
  con `scale(0.88) → 1` y el wordmark se descubre con `clip-path`.
- Fase 2 (100–320ms): una franja de luz periwinkle cruza de izquierda a derecha
  a `-7deg`; la cortina se desliza tras ella y revela la app afuera. El logo
  sale arrastrado por el barrido, no se queda flotando sobre el contenido.
- Todo es `transform`/`opacity`/`clip-path`; no hay canvas ni partículas, así que
  el coste es mínimo y el arranque se siente inmediato.
- Se omite con `prefers-reduced-motion` o `?nosplash=1`; `?splash=always` fuerza
  la reproducción (debug) y gana sobre reduced-motion. `sessionStorage` evita
  repetirlo en el resto de la sesión.
- Fallback: un temporizador de 800ms desmonta el overlay aunque la animación no
  dispare su evento de fin.
- `role="status"` con texto para lectores de pantalla; la capa visual es
  decorativa.

### Tema

- Oscuro es el tema inicial; claro está disponible desde la barra lateral y el
  encabezado móvil. La preferencia se guarda en `localStorage`.
- Los tokens de `@theme` se sustituyen en la raíz para mantener las mismas
  clases y componentes en ambos modos, sin duplicar vistas.
- El tema guardado se aplica antes de montar React para evitar el destello del
  tema incorrecto al recargar.

### HomeHero (`home/HomeHero.tsx` + `home/HeroDeck.tsx`)

- Escena con gradientes radiales, rejilla enmascarada, hairline superior y el
  propio LogoMark como textura al 5%; la atmósfera es estática (sin bucles).
- Dos columnas solo a partir de `1440px`; por debajo, una columna sin deck.
- Titular en dos voces: `Descríbelo.` en Manrope extrabold y `Te encontramos la
  música.` en Instrument Serif itálica con `text-gradient`. Usa `cqw` dentro de
  un `@container`: se adapta al ancho real de la columna, no al viewport.
- `HeroDeck` usa las primeras tres canciones de `GET /api/catalog`; la sección
  de catálogo muestra las siguientes ocho de esa misma respuesta. No usa datos
  mock ni afirma popularidad que el backend no mida.
- Si el catálogo no carga, el home muestra reintento y mantiene sus estados de
  carga y vacío sin rellenar con canciones ficticias.
- El deck se separa 6px en hover. Es decorativo (`aria-hidden`), nunca un
  control duplicado.
- Entrada escalonada de 70ms entre kicker, titular, párrafo, buscador, chips y
  métricas; una sola vez al montar.

### Marca (`layout/Brand.tsx`, `ui/LogoMark.tsx`)

- Mark SVG adaptado de `referencias/logo_upstf.jpeg`: octágono de trazo fino, U
  sólida con extrusión sutil, anillo de match arriba a la derecha y dos píxeles
  abajo a la izquierda. Sin squircle: el contenedor es el octágono.
- El icono vive sobre `ink`/`surface`; el favicon añade un fondo `ink` redondeado
  para que el trazo claro se lea también en pestañas claras.
- Wordmark en línea: `UP` con `text-gradient` y `SPOTIFY` en `fg/80`. El splash
  conserva el lockup apilado con el wordmark debajo del mark.
- Los IDs de gradiente del SVG son únicos por instancia para permitir el uso
  simultáneo en sidebar y header móvil.

### Button (`ui/Button.tsx`)

| Variante | Apariencia | Uso |
|---|---|---|
| `primary` | Gradiente hielo → periwinkle → acero, texto `ink`, sombra | Acción principal |
| `secondary` | `elevated`, texto `fg` | Acción secundaria sólida |
| `outline` | Borde `line`, fondo transparente | Acción neutra |
| `ghost` | Sin fondo, texto `muted` | Controles, navegación |
| `danger` | Borde `line`, rojo al hover | Destructivo |

| Tamaño | Alto | Uso |
|---|---|---|
| `sm` | 32px | Metadatos, retry |
| `md` | 36px | Por defecto |
| `lg` | 40px | CTA, buscador |
| `icon` | 32–40px | Solo icono |

Estados obligatorios: hover, `active:scale-95`, `focus-visible`, `disabled`
(opacidad 40%, sin sombra), `cursor-pointer`.

### Chip (`ui/Chip.tsx`)

- `Chip` → estático (géneros). `ChipButton` → interactivo (sugerencias).
- Fondo `ink/45` con blur, borde `line/70`, texto `muted`; hover a `accent/45`
  con un velo `accent/6`.

### Tooltip (`ui/Tooltip.tsx`)

- Solo CSS, aparece a 8px del disparador, `opacity` 150ms.
- Accesible: `role="tooltip"`, visible con `focus-within`.
- Reemplaza el atributo `title` nativo en controles con icono.

### TrackRow

- Fila de 3 capas: índice/equalizer · portada+texto · similitud/acciones.
- Estado actual: borde `accent/40`, fondo `accent/[0.06]`, título en acento.
- Si no hay `previewUrl`: texto «· sin audio» y no se reproduce.

### PlayerBar

- Barra fija, `surface/75` + `backdrop-blur-2xl`, borde superior `line/80`.
- Progreso en `accent → accent-soft`; en móvil, seek invisible sobre la línea.
- Play deshabilitado si la pista no tiene audio.

### Cover

- Si hay `coverUrl`: `<img>` con `onError` que cae al gradiente.
- Sin portada: receta determinística de `src/lib/cover.ts` con motivo, grano y scrim compartidos.

---

## 7. Estados

Toda vista que carga datos remotos implementa los cuatro:

| Estado | Patrón |
|---|---|
| Cargando | Skeleton con la forma del contenido (no spinner de pantalla) |
| Vacío | Icono + título + explicación + acción sugerida |
| Error | Mensaje claro + botón «Reintentar» |
| Éxito | Contenido |

El vacío del buscador («¿Qué quieres escuchar?») es el ejemplo canónico.

---

## 8. Responsive

| Breakpoint | Ancho | Comportamiento |
|---|---|---|
| base | 375px | Una columna, header + nav inferior, mini player |
| `sm` | 640px | Aparecen barras de similitud y volumen |
| `lg` | 1024px | Sidebar fija; desaparece el header móvil |
| `xl` | 1280px | Panel derecho «Sonando ahora» + cola |
| `min-[1440px]` | 1440px | El hero de Home pasa a dos columnas con `HeroDeck` |

Sin scroll horizontal en ningún tamaño. El player nunca tapa contenido: `main`
tiene su propio scroll y `pb-12`.

---

## 9. Accesibilidad

- Todo control interactivo: `<button>`/`<a>`, `cursor-pointer`, `aria-label`
  cuando no hay texto visible.
- Foco visible global (`:focus-visible` con `outline` de acento, 2px).
- `aria-pressed` en toggles (favorito), `aria-expanded` en divulgaciones.
- Imágenes con `alt`; las decorativas, `aria-hidden`.
- Formularios con `label` o `aria-label`.
- Respeto total de `prefers-reduced-motion`.

---

## 10. Decisiones y descartes

`design-system/upspotify/MASTER.md` propone otra dirección. Se descarta lo
siguiente, con motivo:

| Propuesta del MASTER | Decisión | Motivo |
|---|---|---|
| Paleta verde (`#22C55E`) + índigo | ❌ Descartada | El usuario aprobó la paleta de `referencias/nuevos_colores.jpeg`; el verde acerca demasiado a Spotify |
| Tipografía Righteous + Poppins | ❌ Descartada | Manrope + Inter sostienen mejor la UI; Righteous resta legibilidad en listas. Instrument Serif se limita a acentos editoriales |
| Estructura de landing (hero con mockup, carrusel, reviews) | ❌ Descartada | Es una app *Operate*, no una landing; ver `AGENTS.md` |
| «One section per screen» | ❌ Descartada | Rompería el shell con sidebar + player persistente |
| React Bits Pro (`smoke-type`, `hero-50`) | ❌ No se copia | Es de pago y © reservado; se construyeron equivalentes originales (splash en canvas y hero propio) |

Se conserva del MASTER: la escala de espaciado de 4px, la profundidad de sombras
(en versión azulada) y el checklist de entrega (iconos SVG, cursor, foco,
contraste, responsive, reduced motion).
