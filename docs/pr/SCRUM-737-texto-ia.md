# SCRUM-737 · estimación de calorías a partir de una descripción con Qwen, BAM y USDA

| Campo | Valor |
|---|---|
| Historia | [SCRUM-737](https://desarrollowebleo.atlassian.net/browse/SCRUM-737) · [HU-84] Estimar calorías a partir de una descripción |
| Subtareas | T-215 (SCRUM-753), T-216 (SCRUM-754), T-217 (SCRUM-755), T-218 (SCRUM-756), T-219 (SCRUM-757) |
| Rama → base | `feature/SCRUM-737-texto-ia` → `develop` |
| Pull Request | #<número> |
| Autor / Revisor | Estefanía López / Por asignar |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** nuevo `POST /v1/texto/estimar` en el servicio de IA: Qwen3-4B extrae ingredientes y gramos, cada
ingrediente se busca en la BAM y, si no está, en USDA FoodData Central, y las kcal y macros salen de esa fuente.
Es el port de la sección 10B de `nutrition5k_todo_en_uno.ipynb`.

**Por qué:** criterios de HU-84.

| Criterio | Cómo se cumple | Prueba |
|---|---|---|
| El LLM solo extrae alimentos y gramos en JSON validado con Pydantic | `IngredienteExtraido` (gramos > 0 y ≤ 3 000); un reintento si el JSON no es válido; 422 `TEXT_NOT_UNDERSTOOD` si vuelve a fallar. Qwen además solo *elige* entre candidatos reales | `test_extraccion_*` |
| Las kcal salen de la BAM o de USDA con la fuente de cada alimento | Campo `fuente` por alimento: `BAM` o `USDA <tipo> #<fdcId>` | `test_contrato_y_fuente_por_alimento` |
| Lo que no se encuentra se reporta sin inventar valores | `no_encontrados` con `motivo` (`sin_coincidencia` o `fuente_no_disponible`); no se suma. Si no se encuentra nada: 422 `FOOD_NOT_FOUND` | `test_lo_no_encontrado_*`, `test_usda_caido_*`, `test_nada_encontrado_*` |
| Se mide el error con 30 descripciones | `data/evaluacion_texto.json` (30 casos con referencia USDA) y `scripts/evaluar_texto.py` (MAPE global y por tipo de porción, p50/p95) | `test_conjunto_de_30_descripciones`, `test_metricas` |

**Tipo de cambio:** funcionalidad nueva.

**Impacto en contratos:**

| Área | ¿Cambia? | Detalle |
|---|---|---|
| API del servicio de IA | Sí | `POST /v1/texto/estimar` (nuevo; no rompe nada) |
| Base de datos | No | — |
| Configuración | Sí | `IA_LLM`, `IA_LLM_URL`, `IA_LLM_MODELO`, `IA_BAM_PATH`, `IA_BAM_COLUMNAS`, `IA_USDA_API_KEY`, `IA_USDA_CACHE_PATH` (en `.env.example`) |
| Dependencias | Sí | `rapidfuzz>=3.9`, `openpyxl>=3.1` |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `ia-service/app/llm.py` | A | Clientes de Qwen: OpenAI-compatible (Ollama/vLLM, temperatura 0), `transformers` (celda 10B.3) y falso |
| `ia-service/app/texto/bam.py` | A | T-215: carga Excel/CSV, encuentra el encabezado en las primeras 20 filas y detecta columnas |
| `ia-service/app/texto/extraccion.py` | A | T-216: prompts del notebook, validación con Pydantic y reintento |
| `ia-service/app/texto/usda.py` | A | T-217: búsqueda en FoodData Central (Foundation, SR Legacy, FNDDS), clave en header, caché SQLite de 30 días |
| `ia-service/app/texto/busqueda.py` | A | T-217: rapidfuzz en la BAM primero, USDA después; Qwen elige la opción o 0 |
| `ia-service/app/texto/servicio.py`, `esquemas.py`, `router.py` | A | T-218: composición nutricional, contrato y endpoint |
| `ia-service/app/{config,errores,main}.py` | M | Variables nuevas, errores 422 y carga de `llm`, `bam` y `usda` en `/ready` |
| `ia-service/data/evaluacion_texto.json`, `scripts/evaluar_texto.py` | A | T-219 |
| `ia-service/docker-compose.yml` | M | Perfil `llm` con Ollama, sin puertos publicados |
| `ia-service/tests/test_texto.py`, `test_evaluacion_texto.py` | A | 31 pruebas nuevas, sin red ni GPU |

**Endpoints:** `POST /v1/texto/estimar` → 200, 401, 422 (`TEXT_NOT_UNDERSTOOD`, `FOOD_NOT_FOUND`, `VALIDATION_ERROR`), 503.

## 3. Pruebas y resultados

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ |
| `pytest -q -m "not regresion"` | ✅ 104 passed (73 antes + 31 nuevas) |

### 3.2 Manuales

Prueba de punta a punta del 2026-12-05: el backend (SCRUM-739) llamó a este endpoint con una BAM de prueba. Para
«150 g de arroz blanco cocido y 100 g de frijol negro cocido» devolvió los dos alimentos con fuente `BAM` y 195 + 132
kcal. Para «hola, ¿qué tal?» devolvió 422 `TEXT_NOT_UNDERSTOOD`.

### 3.3 Pendiente

`scripts/evaluar_texto.py` necesita Qwen corriendo (Ollama) y una clave de USDA; en el entorno donde se programó no
había acceso a ninguno. Falta correrlo y anotar el MAPE en el PR.

## 4. Riesgos y reversión

- **Riesgos:** latencia del LLM en CPU (ver ADR-IA-01 en SCRUM-740); límite de la API de USDA (mitigado con la caché).
  Sin archivo de BAM todo se busca en USDA (como en el notebook): conviene subir `data/BAM.xlsx` al servidor.
- **Privacidad:** el texto del usuario no se registra en ningún log (`test_el_texto_del_usuario_no_aparece_en_los_logs`).
- **Cómo revertir:** `git revert <sha>`; no hay migraciones.
