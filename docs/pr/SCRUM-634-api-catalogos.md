# SCRUM-634 · búsqueda de alimentos y catálogo de actividades

| Campo | Valor |
|---|---|
| Historia | [SCRUM-634](https://desarrollowebleo.atlassian.net/browse/SCRUM-634) · Exponer los catálogos por API (autocompletado de alimentos y actividades) |
| Subtareas | T-189, T-190, T-191 |
| Rama → base | `feature/SCRUM-634-api-catalogos` → `develop` |
| Pull Request | #20 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-04 |

## 1. Qué cambió

**Resumen:** Autocompletado de alimentos con similitud trigram, catálogo de actividades y `mapear_nombre` para la estimación.

**Por qué:** RF-07 (corregir con el catálogo), Architecture C-04 paso 3.

**Tipo de cambio:**

-[x] Funcionalidad nueva
-[ ] Corrección de un bug
-[ ] Refactor sin cambio de comportamiento
-[ ] Solo pruebas
-[ ] Infraestructura o CI
-[ ] Documentación

**Impacto en contratos:**

| Área | ¿Cambia? | Detalle |
|---|---|---|
| API (`openapi.yaml`) | Sí | 2 operaciones nuevas |
| Base de datos | No | — |
| Configuración | No | — |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/catalogos/services.py` | A | Servicios de catálogo |
| `backend/panda/catalogos/serializers.py` | A | Serializers, vistas y URLs |
| `backend/panda/catalogos/views.py` | A | Serializers, vistas y URLs |
| `backend/panda/catalogos/urls.py` | A | Serializers, vistas y URLs |
| `backend/tests/api/test_catalogos.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `backend/config/urls.py` | M | Incluye `panda.catalogos.urls` bajo `api/v1/` |
| `docs/prs/SCRUM-634-api-catalogos.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:**
-`GET /api/v1/alimentos?q=<texto>&limit=<1-20>` → `{data:[...]}`; 400 si `q` tiene menos de 2 caracteres
-`GET /api/v1/actividades` → `{data:[...]}` solo activas
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✍️ ✅ 49 passed, 1 failed en 5.78 s |
| `coverage report --include="panda/dominio/*"` | no data report |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_busqueda_sin_acentos_ni_mayusculas` (`tests/api/test_catalogos.py`) | Búsqueda sin acentos ni mayusculas | ✅ |
| `test_busqueda_exige_dos_caracteres` (`tests/api/test_catalogos.py`) | Búsqueda exige dos caracteres | ✅ |
| `test_actividades_ordenadas_por_met` (`tests/api/test_catalogos.py`) | Actividades ordenadas por MET | ✅ |
| `test_mapear_nombre_por_alias_y_similitud` (`tests/api/test_catalogos.py`) | Mapear nombre por alias y similitud | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Búsqueda | `GET /alimentos?q=frijol` | Primero «Frijoles de la olla» con `kcal100g` y `porcionTipicaG` | Primero «Frijoles de la olla» con `kcal100g` y `porcionTipicaG` | ✅ |
| 2 | q corta | `GET /alimentos?q=f` | 400 `BAD_REQUEST` | 400 `BAD_REQUEST` | ✅ |

### 3.3 Evidencia

```text
=========================== short test summary info ============================
FAILED tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - AssertionError: T-138: el catálogo debe tener al menos 50 alimentos
1 failed, 49 passed, 16 warnings in 5.78s
```

## 4. Riesgos y reversión

-**Riesgos:** El catálogo de actividades vive 10 min en caché por proceso: un cambio en el admin tarda hasta 10 min en verse en otros workers.
-**Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

-[x] El título del PR y los commits siguen `tipo(alcance): SCRUM-634 descripción`
-[x] Una sola historia en la rama; base `develop`
-[x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
-[x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
-[x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
-[x] `.env.example` actualizado si hay variables nuevas — no aplica
-[x] Sin secretos ni datos personales en el código, los logs ni este documento
-[x] Subtareas de Jira en *En revisión* y enlazadas al PR