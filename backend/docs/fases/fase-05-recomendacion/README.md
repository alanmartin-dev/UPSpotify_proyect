# Fase 05 — Recomendaciones (3 por canción)

> Flujo de datos de la fase (con "De Música Ligera" paso a paso): [PIPELINE.md](PIPELINE.md)

> Estado: ✅ terminada · Fecha: 2026-12-03 · Rama: `backend` · Commit: `2b8fd12`

## 1. Qué se hizo
- **Objetivo:** para cada canción del top de la búsqueda, recomendar las **3 canciones más similares**, distintas de las del top.
- **Requisito del PDF que cubre:** **R2** — *"Para cada una de las canciones devueltas se debe recomendar las tres canciones más similares (diferentes a las anteriores 10)."* Con la F4, el requisito 2 del PDF queda **completo** en el backend: top 10 por coseno + 3 recomendaciones por canción.
- **Resultado:** `search` devuelve, bajo cada resultado, sus 3 recomendaciones con el coseno. La búsqueda completa con recomendaciones tarda 16 ms.

| Archivo | Para qué |
|---|---|
| `app/retrieval/recommender.py` | `TfidfRecommender`: `similar()` (coseno canción–canción) y `recommend()` (regla voraz) |
| `app/domain/ports.py` | puerto `Recommender` (la F8 hará `EmbeddingRecommender` con el mismo puerto) |
| `app/domain/models.py` | `RelatedSong`; `SearchResult.related` |
| `app/services/search_service.py` | recibe el `Recommender` por inyección; una sola lectura a la BD para top + recomendaciones |
| `app/cli.py` | composición (`TfidfRecommender` sobre el índice de la F3) y salida `↳ recomendada …` |

## 2. Decisiones y por qué
| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Similitud = coseno TF-IDF entre canciones completas (índice de la F3) | otro modelo; usar el canal de título | el PDF pide el mismo "modelo coseno vectorial"; recomendar es comparar contenido, no lo que escribió el usuario |
| Calcular al vuelo (`M · M[c]ᵀ`) | precalcular una matriz 2100 × 2100 o los 50 vecinos de cada canción | 0,77 ms por canción; sin artefacto nuevo y siempre coherente con el índice |
| Regla voraz en el orden del top (el 1.º elige primero) | optimizar la asignación global | simple, determinista y fácil de explicar; el resultado más relevante obtiene sus mejores vecinos |
| Excluir el top **y** las ya recomendadas | solo excluir el top | el PDF exige "diferentes a las anteriores 10"; el contrato del front pide no repetir entre grupos |
| Solo coseno > 0 (hasta 3) | rellenar hasta 3 con coseno 0 | misma regla que la F4: nunca mostrar algo sin relación. **Medido:** en 8605 grupos reales siempre hubo 3 con coseno > 0 |
| `recommender` opcional en `SearchService` | obligatorio | permite probar la búsqueda sola (F4) y cambiar de modelo en la F8 sin tocar el servicio |

## 3. Pseudocódigo
```
recommend(top_ids, k = 3):
    usadas ← conjunto(top_ids)
    para cada c en top_ids (en orden):
        s ← clip(M · M[c]ᵀ, 0, 1)                    # coseno de c con las 2100
        recs[c] ← primeras k de orden(s ↓, id ↑) con s > 0, id ≠ c, id ∉ usadas
        usadas ← usadas ∪ recs[c]
    devolver recs
```

## 4. Cómo se probó

**Tests (TDD): rojo → verde.** Rojo inicial: `ModuleNotFoundError: app.retrieval.recommender` ([`evidencia/pytest-rojo.txt`](evidencia/pytest-rojo.txt)). Verde final: **168/168** (F0–F5) ([`evidencia/pytest-verde.txt`](evidencia/pytest-verde.txt)) + **6/6 sobre tu corpus real** (`pytest -m corpus`, [`evidencia/pytest-corpus.txt`](evidencia/pytest-corpus.txt)).

| Test | Qué garantiza |
|---|---|
| `test_recommender.py` (6) | las 3 de mayor coseno (con un duplicado exacto → coseno 1); nunca del top ni la propia canción; el 1.º elige primero y no se repiten entre grupos (comparado con el cálculo exacto); solo coseno > 0 (una canción aislada → `[]`); empates por id (calculado a mano: idf de luna 0,125, de noche 0,301 → `[40, 20, 30]`); orden del top |
| `test_search_service.py` (+3) | cada resultado trae sus recomendaciones con los datos de la canción; **una sola lectura** a la BD; `no_match` → sin recomendaciones; sin recomendador → `related = {}` |
| `test_corpus.py` (+2, `-m corpus`) | 200 búsquedas reales: 3 recomendaciones por resultado, fuera del top, sin repetir, ordenadas, coseno ∈ (0, 1] |

**Incidencias (registradas con honestidad):**
- El primer test de la regla voraz tenía un `or` que lo hacía casi imposible de fallar. Antes de implementar se reemplazó por una comparación exacta con los cosenos reales.
- El test de empates esperaba `[20, 30]` primero. Calculado a mano, el documento "noche" (40) tiene coseno 0,924 y va antes, así que se corrigió el valor esperado a `[40, 20, 30]` con el cálculo en el propio test.
- Los 2 tests nuevos de `test_corpus.py` se escribieron con la implementación ya hecha: su rojo no está confirmado.

**Ejecución reproducible**
| Parámetro | Valor |
|---|---|
| Seed | `random.Random(42)`: 300 canciones (títulos, título+artista y versos) para el blast radius; 200 títulos para tiempos y para `test_corpus` |
| Entorno | Docker · `upspotify-search:dev` (python:3.12-slim) + `pgvector/pgvector:pg16` |
| Repeticiones (N) | 5, tras 20 consultas de calentamiento |
| Determinismo | "amor eterno" 5 veces → mismas recomendaciones ✅ |

**Specs de la PC** ([`evidencia/env.json`](evidencia/env.json))
| CPU | Núcleos / hilos | RAM | SO contenedor | Kernel host | Python | Librerías |
|---|---|---|---|---|---|---|
| AMD Ryzen 7 7730U | 8 / 16 | 36 GB | Debian 13 | 7.0.0-43-generic | 3.12.16 | numpy 2.5.5 · scipy 1.18.1 · nltk 3.10.4 · SQLAlchemy 2.1.9 |

**Tiempos** ([`evidencia/timings.csv`](evidencia/timings.csv), media por consulta)
| Operación | Media | Desv. |
|---|---|---|
| Recomendaciones para las 10 canciones del top | 7,735 ms | 0,133 |
| Búsqueda completa **con** recomendaciones | **16,069 ms** | 0,183 |
| Búsqueda sin recomendaciones (F4, referencia) | 7,082 ms | 0,162 |

## 5. Capturas
| Qué muestra | Imagen |
|---|---|
| Specs de la PC | ![](img/01-env.png) |
| TDD rojo | ![](img/02-pytest-rojo.png) |
| TDD verde 168/168 | ![](img/03-pytest-verde.png) |
| `pytest -m corpus` 6/6 | ![](img/04-pytest-corpus.png) |
| "De Música Ligera" con recomendaciones | ![](img/05-search-de-musica-ligera.png) |
| "numb" con recomendaciones | ![](img/06-search-numb.png) |
| "123": sin resultados ni recomendaciones | ![](img/07-search-123.png) |
| Por qué se recomiendan (términos en común) | ![](img/08-ejemplo-de-musica-ligera.png) |
| Blast radius (900 consultas) | ![](img/09-blast-radius.png) |
| Tiempos | ![](img/10-tiempos.png) |

## 6. Cómo probarlo tú
Desde `backend/`, con Postgres levantado (`docker compose up -d postgres`) y los índices construidos (`python -m app.cli index`):
```bash
# 1. Tests (rápidos + sobre tu corpus)
docker compose run --rm search-service pytest -q
# → "168 passed"
docker compose run --rm search-service pytest -m corpus
# → "6 passed"

# 2. Buscar y ver las recomendaciones
docker compose run --rm search-service python -m app.cli search "De Música Ligera"
# → 1.º De Música Ligera, con
#     ↳ recomendada [0.0994] La Voz — Canserbero
#     ↳ recomendada [0.0937] Coral — Soda Stereo
#     ↳ recomendada [0.0933] Paramar — Los Prisioneros
#   y ninguna recomendación es una de las 10 del top ni se repite

# 3. Con cualquier canción tuya
docker compose run --rm search-service python -m app.cli songs "caifanes"
docker compose run --rm search-service python -m app.cli search "La Célula Que Explota"

# 4. Sin coincidencias → sin recomendaciones
docker compose run --rm search-service python -m app.cli search "123"
# → "No se encontraron canciones relacionadas"
```

## 7. Blast radius y pendientes
- **Hecho del que depende la F6** (y el front): `related` cumple el PDF y el contrato con cualquier consulta. **Probado ejecutándolo** con **900 consultas reales** (seed 42) → **9/9 invariantes OK** ([`evidencia/blast-radius.txt`](evidencia/blast-radius.txt)):
  - `no_match` → sin recomendaciones;
  - cada resultado tiene su entrada;
  - ≤ 3 recomendaciones, nunca del top ni la propia canción, sin repetir entre grupos;
  - orden descendente, coseno ∈ (0, 1] y siempre con `previewUrl`.
  - **8605 grupos, todos con 3 recomendaciones.**
- **Coherencia** (dato para el informe; el modelo **no usa** el género, solo las palabras de las letras):

  | Recomendación vs. canción de origen | % |
  |---|---|
  | mismo género | **73,3 %** |
  | mismo idioma | 99,6 % |
  | mismo artista principal | 31,2 % |
- **Qué podría romper:**
  - El artista forma parte del texto de cada canción (F2), así que comparte peso en el coseno: un 31 % de las recomendaciones son del mismo artista ("Coral" para "De Música Ligera"). Es razonable para un recomendador, pero si se quisiera más variedad habría que quitar el artista del vector o penalizarlo.
  - Si el índice de la F3 se reconstruye, las recomendaciones cambian con él (no hay artefacto aparte que desincronizar).
- **Pendientes:**
  - Propuesto al front en `docs/contract-proposal.md` §4: `related` con **hasta** 3 (solo coseno > 0).
  - Commit de F5: esperando OK.
