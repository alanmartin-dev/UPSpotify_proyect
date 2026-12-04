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

Base nocturna azulada con paleta Azure profundo. El azul es el color de acción;
el ámbar `signal` identifica únicamente estados personales como favoritos.

| Token Tailwind | Hex | Uso |
|---|---|---|
| `ink` | `#060A14` | Fondo global |
| `surface` | `#0A101E` | Sidebar, tarjetas, panel derecho |
| `elevated` | `#111A2E` | Hover, filas activas, superficies elevadas |
| `line` | `#1F2C47` | Bordes y separadores |
| `accent` | `#4F8CFF` | Play, enlaces, foco, similitud |
| `accent-strong` | `#1D4ED8` | Extremo oscuro del gradiente de acción |
| `accent-soft` | `#8B7CFF` | Extremo violeta del gradiente |
| `highlight` | `#A9C7FF` | Acento claro de marca y titulares |
| `signal` | `#E9C27C` | Favoritos guardados y su contador; nunca una acción |
| `track` | `#243353` | Pista de barras y sliders |
| `fg` | `#F2F6FC` | Texto principal |
| `muted` | `#94A3BE` | Texto secundario, metadatos |
| `danger` | `red-400` (`#F87171`) | Acciones destructivas, solo en estado hover |

**Gradiente de marca:** `linear-gradient(100deg, #A9C7FF, #4F8CFF, #8B7CFF)`.
Se usa en el wordmark, el mark y las acciones primarias según el componente.

**Reglas**
- El color nunca es el único indicador de estado: siempre acompaña texto,
  icono o forma. `signal` se reserva para favoritos y nunca comunica una acción.
- Contraste mínimo 4.5:1 para texto normal; 3:1 para texto grande.
- No introducir otros colores de acción. Las portadas generadas usan recetas
  oscuras y deterministas definidas en `src/lib/cover.ts`.

---

## 3. Tipografía

| Rol | Fuente | Pesos | Uso |
|---|---|---|---|
| Display | **Sora** | 600–700 | Marca, H1/H2, títulos de track destacados |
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
- `tracking` negativo solo en titulares grandes (`-0.02em` máx).
- No usar más de dos pesos por vista.
- No mezclar otra familia: Sora e Inter son las únicas.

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

**Sombras:** solo dos, ambas azuladas.
- `shadow-lg shadow-accent/20` → botón de acción.
- `shadow-2xl shadow-black/50` → portada grande del panel derecho.

No usar sombras grises neutras: sobre fondo azul se ven sucias.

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

### Splash «UPSmoke» (`onboarding/SplashScreen.tsx`)

Ritual de arranque, **una vez por sesión**. No es una landing ni bloquea la app:
`AppRouter` ya está montado debajo desde el primer frame.

- Wordmark apilado: `UP` grande con gradiente highlight→azul→violeta y `Spotify` debajo en
  blanco. Se dibuja en un canvas offscreen, se muestrean sus píxeles y cada
  muestra es una partícula con sprite radial cacheado (`lib/smokeSplash.ts`).
- Línea de tiempo: convergencia (760ms) → asentamiento (1180ms) → disolución
  (1780ms) → fin a 1990ms. El overlay empieza a desvanecerse a 1560ms.
- Presupuesto: ~4600 partículas en desktop, ~2400 en móvil, DPR máximo 2,
  sprites con `drawImage` (nunca `shadowBlur` por partícula).
- Se omite con `prefers-reduced-motion`, `?nosplash=1`, `?splash=always` fuerza
  la reproducción (debug) y `sessionStorage` evita repetirlo.
- Fallback: si no hay canvas o falla el muestreo, el overlay se cierra solo;
  un temporizador de 2.6s garantiza que nunca tape la app.
- `role="status"` con texto para lectores de pantalla; el canvas es decorativo.

### HomeHero (`home/HomeHero.tsx` + `home/HeroDeck.tsx`)

- Escena con gradientes radiales, rejilla enmascarada y hairline superior; la
  atmósfera es estática (sin bucles).
- Dos columnas solo a partir de `1440px`; por debajo, una columna sin deck.
- El titular usa `clamp(2.05rem, 10.5cqw, 2.95rem)` dentro de un `@container`:
  se adapta al ancho real de la columna, no al viewport.
- `HeroDeck` abanica tres portadas reales del catálogo; se separan 6px en hover.
  Es decorativo (`aria-hidden`), nunca un control duplicado.
- Entrada escalonada de 70ms entre kicker, titular, párrafo, buscador, chips y
  métricas; una sola vez al montar.

### Marca (`layout/Brand.tsx`, `ui/LogoMark.tsx`)

- Mark SVG propio «U coseno»: un trazo en U que termina en el nodo de match, sobre
  squircle con el gradiente de marca. Se comparte con `public/favicon.svg`.
- Wordmark en línea: `UP` con `text-gradient` y `Spotify` en `fg`; el splash
  conserva el lockup apilado.
- Los IDs de gradiente del SVG son únicos por instancia para permitir el uso
  simultáneo en sidebar y header móvil.

### Button (`ui/Button.tsx`)

| Variante | Apariencia | Uso |
|---|---|---|
| `primary` | Gradiente azul, texto `ink`, sombra | Acción principal |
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
- Fondo `ink/40`, borde `line/80`, texto `muted`; hover a `accent/50`.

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
| Paleta verde (`#22C55E`) + índigo | ❌ Descartada | El usuario aprobó negro + azul; el verde acerca demasiado a Spotify |
| Tipografía Righteous + Poppins | ❌ Descartada | Sora + Inter ya implementadas y aprobadas; Righteous resta legibilidad en listas |
| Estructura de landing (hero con mockup, carrusel, reviews) | ❌ Descartada | Es una app *Operate*, no una landing; ver `AGENTS.md` |
| «One section per screen» | ❌ Descartada | Rompería el shell con sidebar + player persistente |
| React Bits Pro (`smoke-type`, `hero-50`) | ❌ No se copia | Es de pago y © reservado; se construyeron equivalentes originales (splash en canvas y hero propio) |

Se conserva del MASTER: la escala de espaciado de 4px, la profundidad de sombras
(en versión azulada) y el checklist de entrega (iconos SVG, cursor, foco,
contraste, responsive, reduced motion).
