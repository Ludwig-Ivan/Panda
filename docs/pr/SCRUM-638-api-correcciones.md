# SCRUM-638 · correcciones con auditoría y recálculo sin visión

| Campo | Valor |
|---|---|
| Historia | [SCRUM-638](https://desarrollowebleo.atlassian.net/browse/SCRUM-638) · Exponer la API de correcciones con auditoría y recálculo |
| Subtareas | T-203, T-204, T-205, T-206 |
| Rama → base | `feature/SCRUM-638-api-correcciones` → `develop` |
| Pull Request | #30 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** Correcciones de items (agregar, editar, eliminar) con `select_for_update`, auditoría en `correcciones` y recálculo sin volver a llamar a visión.

**Por qué:** RF-07, RF-07b, RD-06 (no quitar el último item de una comida confirmada), RNF-CU-05.

**Tipo de cambio:**

- [x] Funcionalidad nueva
- [ ] Corrección de un bug
- [ ] Refactor sin cambio de comportamiento
- [ ] Solo pruebas
- [ ] Infraestructura o CI
- [ ] Documentación

**Impacto en contratos:**

| Área | ¿Cambia? | Detalle |
|---|---|---|
| API (`openapi.yaml`) | Sí | 4 operaciones nuevas |
| Base de datos | No | — |
| Configuración | No | — |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/comidas/services.py` | M | Servicio de comidas |
| `backend/panda/comidas/serializers.py` | M | Serializers |
| `backend/panda/comidas/views.py` | M | Vistas |
| `backend/panda/comidas/urls.py` | M | URLs de comidas |
| `backend/tests/api/test_correcciones.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `backend/tests/api/test_comidas.py` | A | Pruebas del Paso 17.4 que cubren esta historia |
| `docs/prs/SCRUM-638-api-correcciones.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:**
-`POST /api/v1/comidas/{id}/items` → 200 con la comida recalculada; 400 si supera 20 items o 5000 kcal
-`PATCH /api/v1/comidas/{id}/items/{itemId}` → 200; el item pasa a `origen: usuario`
-`DELETE /api/v1/comidas/{id}/items/{itemId}` → 200; 409 `LAST_ITEM`
-`GET /api/v1/comidas/{id}/correcciones` → historial de cambios
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 73 passed, 1 xfailed en 10.31 s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_agregar_alimento_libre_queda_auditado` (`tests/api/test_correcciones.py`) | Agregar alimento libre queda auditado | ✅ |
| `test_recalcular_no_llama_a_vision` (`tests/api/test_correcciones.py`) | Recalcular no llama a visión | ✅ |
| `test_corregir_porcion_recalcula_y_audita` (`tests/api/test_comidas.py`) | Corregir porción recalcula y audita | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Corregir porción | `PATCH .../items/<frijoles>` con `{"porcionG":300}` | Item 267 kcal; total 580; 1 corrección `editar` | Item 267 kcal; total 580; 1 corrección `editar` | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
73 passed, 1 xfailed, 26 warnings in 10.31s
```

## 4. Riesgos y reversión

- **Riesgos:** Ninguno de datos: cada corrección queda auditada y la estimación original no se toca.
- **Cómo revertir:** `git revert` del squash; sin migraciones.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-638 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR