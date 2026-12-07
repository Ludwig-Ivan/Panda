# SCRUM-739 · consumir texto, actividad y asistente del servicio de IA

| Campo | Valor |
|---|---|
| Historia | [SCRUM-739](https://desarrollowebleo.atlassian.net/browse/SCRUM-739) · [HU-86] Consumir las rutas de texto y actividad del servicio de IA desde el backend |
| Subtareas | T-224 (SCRUM-762), T-225 (SCRUM-763) · parte backend de HU-63 (SCRUM-457) |
| Rama → base | `feature/SCRUM-739-cliente-ia-backend` → `feature/SCRUM-637-adaptador-vision` |
| Pull Request | #<número> |
| Autor / Revisor | Estefanía López / Por asignar |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Nota:** la historia dice «backend FastAPI», pero el backend de Panda es Django REST Framework (AD-02). Se
implementó en Django con el mismo comportamiento; conviene corregir el título de la historia en Jira.

| Criterio de HU-86 | Cómo se cumple | Prueba |
|---|---|---|
| Cliente que mapea errores: transitorios con un reintento y permanentes | `ClienteIA`: timeout, red, 429 y 5xx → un reintento y luego 503 `AI_UNAVAILABLE`; 401, otros 4xx y JSON inválido → 502 `AI_BAD_RESPONSE` sin reintento; los 422 con mensaje para la persona (`TEXT_NOT_UNDERSTOOD`, `FOOD_NOT_FOUND`) se reenvían | `test_texto_reintenta_*`, `test_texto_dos_fallos_*`, `test_texto_reenvia_*`, `test_texto_errores_permanentes_*` |
| Los endpoints aparecen en el OpenAPI | `extend_schema` en las 4 vistas; `spectacular --validate` sin advertencias | — |
| El resultado se guarda en el historial | `POST /comidas/texto` crea una `Comida` en borrador con `origen = texto`, sus `ComidaItem` y la respuesta en `estimacion_original` | `test_texto_crea_la_comida_en_borrador_con_sus_fuentes` |

**Endpoints nuevos:**

| Endpoint | Qué hace | Códigos |
|---|---|---|
| `POST /api/v1/comidas/texto` | Descripción → comida en borrador. Exige perfil y avisos vigentes (RD-01), límite `estimaciones` (5/min) | 201, 400, 401, 409, 422, 429, 502, 503 |
| `GET /api/v1/actividad/catalogo?categoria=` | Compendio 2024 según la edad del perfil | 200, 409, 502, 503 |
| `POST /api/v1/actividad/calcular` | Minutos con el peso y la edad del perfil | 200, 400, 404, 409, 502, 503 |
| `POST /api/v1/asistente` | Asistente (HU-63) con el contexto de quien pregunta; no guarda conversaciones; límite `asistente` (20/min) | 200, 400, 401, 502, 503 |

Las kcal del texto vienen de una tabla de composición (BAM o USDA), no del modelo: los items se guardan con
`fuente_kcal = catalogo` y el rango lo calcula `dominio.calorias` (confianza 0.90 si la persona dio los gramos y 0.60
si se estimaron).

**Impacto en contratos:**

| Área | ¿Cambia? | Detalle |
|---|---|---|
| API (`openapi.yaml`) | Sí | 4 endpoints nuevos; nada existente cambia. Regenerar `openapi.yaml` (SCRUM-428) |
| Base de datos | Sí | `comidas/0003_origen_texto.py`: `origen` admite `texto` (constraint `ck_comidas_origen` actualizado; reversible) |
| Configuración | Sí | Usa `IA_SERVICE_URL` y `VISION_API_KEY` de SCRUM-637; tasa `asistente: 20/min` |
| Dependencias | No | httpx ya viene de SCRUM-637 |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/estimacion/ia_cliente.py` | A | Cliente y mapeo de errores (T-224) |
| `backend/panda/estimacion/texto.py` | A | Guarda la comida estimada por texto |
| `backend/panda/estimacion/{serializers,views,urls}.py` | A/M | Endpoints y OpenAPI (T-225) |
| `backend/config/urls.py`, `config/settings/base.py` | M | Rutas y tasa del asistente |
| `backend/panda/comidas/models.py`, `migrations/0003_origen_texto.py` | M/A | Origen `texto` |
| `backend/tests/estimacion/test_ia_endpoints.py` | A | 17 pruebas con el servicio de IA simulado |

## 3. Pruebas y resultados

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ |
| `mypy panda config` | ✅ Success |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `python manage.py spectacular --validate` | ✅ sin advertencias |
| `pytest -q` | ✅ 92 passed, 1 xfailed |

Punta a punta (2026-12-05), backend + servicio de IA por HTTP:

| Caso | Resultado |
|---|---|
| «150 g de arroz blanco cocido y 100 g de frijol negro cocido» | 201, comida `texto` en borrador, 195 + 132 kcal de la BAM, total 330 |
| «hola, ¿qué tal?» | 422 `TEXT_NOT_UNDERSTOOD` |
| Catálogo con perfil de 30 años | Compendio de Adultos 2024, K = 3.5 |
| 500 kcal, 200 kg, MET 3.8 (caso de HU-85) | 51 min |
| Asistente en tema / fuera de tema | `enTema: true` / redirección con `enTema: false` |

## 4. Riesgos y reversión

- **Riesgos:** la migración toca `comidas` (de Ludwig): revisar juntos. El asistente usa las comidas de las últimas
  24 h, no del día calendario, porque `TIME_ZONE` es UTC.
- **Cómo revertir:** `python manage.py migrate comidas 0002` y `git revert <sha>`.
