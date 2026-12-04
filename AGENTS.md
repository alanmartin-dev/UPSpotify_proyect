# Reglas de UI/UX y Orden de Prioridad de Skills

Cuando trabajes en la interfaz de este proyecto, aplica las skills en este orden según la fase de la tarea:

1. **Arquitectura UX, paleta, tipografía y componentes base:** `ui-ux-pro-max` como guía estructural principal.
2. **Dirección visual y anti-plantilla genérica:** `taste-skill` (`design-taste-frontend`) para elevar la composición visual y evitar diseños genéricos.
3. **Microinteracciones y movimiento:** `emil-design-eng`, `animate` e `improve-animations` exclusivamente para transiciones, curvas y respuesta táctil en web.
4. **Auditoría, crítica y pulido final:** `impeccable` cuando se pida revisar, auditar o refinar una vista ya construida.

## Precedencia (app vs. landing)

- **Superficies de app** (`/`, `/search`, `/library` y el reproductor): mandan `ui-ux-pro-max` e `impeccable` en modo *Operate*. De `taste-skill` se aplican solo sistema visual, tipografía, copy y anti-plantilla; **no** sus reglas de landing («one section per screen», fotografía obligatoria, frames de dispositivo).
- **Landing pública:** si algún día se construye, `taste-skill` manda completo.
- **Movimiento:** solo la fase 3 puede introducir animaciones o curvas. Las demás skills no definen motion.
- **Fuente de verdad visual:** `DESIGN.md` en la raíz del repo. `design-system/upspotify/MASTER.md` es *input*; cuando discrepen, gana `DESIGN.md`.
- Si dos skills proponen criterios visuales opuestos, prioriza la legibilidad y la jerarquía funcional definidas por `ui-ux-pro-max` y `taste-skill`.
