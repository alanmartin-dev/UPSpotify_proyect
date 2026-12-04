# Fase NN — <nombre>

> Flujo de datos de la fase: [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: AAAA-MM-DD · Rama: `backend` · Commit: `<hash o "sin commit">`

## 1. Qué se hizo
- **Objetivo:** …
- **Requisito del PDF que cubre:** R? / B? — "<cita breve>"
- **Cambios:** archivos/módulos creados o modificados.

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| … | … | … |

## 3. Diagrama / pseudocódigo
![diagrama](img/<nombre>.svg)

<sub>Fuente editable: [`img/<nombre>.mmd`](img/<nombre>.mmd) · se regenera con `scripts/render-diagrams.sh`</sub>

## 4. Cómo se probó
**Tests (TDD):** rojo → verde
| Test | Falló antes por | Pasa después |
|---|---|---|
| `tests/…::test_…` | … | ✅ |

Salida completa: [`evidencia/pytest.txt`](evidencia/pytest.txt)

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | … |
| Entorno | local · Docker (`imagen:tag`) |
| Repeticiones (N) | … |
| Comando | `…` |

**Specs de la PC** (`python -m app.cli env` → [`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos/hilos | RAM | SO | Python | Docker | Librerías clave |
|---|---|---|---|---|---|---|
| … | … | … | … | … | … | … |

**Tiempos** ([`evidencia/timings.csv`](evidencia/timings.csv))
| Operación | Media (ms) | Desv. (ms) | N |
|---|---|---|---|
| … | … | … | … |

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| Tests en verde | ![](img/pytest.png) |
| Ejecución | ![](img/…png) |

## 6. Cómo probarlo tú
```bash
# 1. <qué hace>
<comando>
# → Debes ver: …

# 2. <qué hace>
<comando>
# → Debes ver: …
```

## 7. Blast radius y pendientes
- **Hecho del que depende que esto sea seguro:** … — **probado con:** `<script/test>` (salida en `evidencia/…`).
- **Qué podría romper:** …
- **Pendientes:** …
