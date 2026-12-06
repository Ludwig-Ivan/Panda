# SCRUM-454 · eliminar comida, foto e historial con borrado en r2

| Campo | Valor |
|---|---|
| Historia | [SCRUM-454](https://desarrollowebleo.atlassian.net/browse/SCRUM-454) · Eliminar comidas, fotos o el historial |
| Subtareas | T-094, T-095 |
| Rama → base | `feature/SCRUM-454-eliminar-comidas` → `develop` |
| Pull Request | #39 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** Eliminar una comida, solo su foto o todo el historial (con `X-Confirm`), borrando las fotos de R2 después del commit.

**Por qué:** RF-17, RNF-CU-02.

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
| API (`openapi.yaml`) | Sí | 3 operaciones nuevas |
| Base de datos | No | — |
| Configuración | No | — |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/comidas/services.py` | M | Servicio de comidas |
| `backend/panda/comidas/views.py` | M | Vistas |
| `backend/tests/api/test_borrado.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `backend/tests/api/test_comidas.py` | M | Pruebas del Paso 17.4 que cubren esta historia |
| `docs/prs/SCRUM-454-eliminar-comidas.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:**
- `DELETE /api/v1/comidas/{id}` → 204
- `DELETE /api/v1/comidas/{id}/foto` → 204; 404 si no tiene foto
- `DELETE /api/v1/comidas` con `X-Confirm: eliminar-historial` → 204; sin el header → 400 `CONFIRMATION_REQUIRED`
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 80 passed, 1 xfailed en 11.58 s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_eliminar_foto_conserva_la_comida` (`tests/api/test_borrado.py`) | Eliminar foto conserva la comida | ✅ |
| `test_borrado_masivo_exige_confirmacion` (`tests/api/test_comidas.py`) | Borrado masivo exige confirmación | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Sin confirmación | `DELETE /comidas` | 400 `CONFIRMATION_REQUIRED` | 400 `CONFIRMATION_REQUIRED` | ✅ |
| 2 | Con confirmación | `DELETE /comidas -H 'X-Confirm: eliminar-historial'` | 204; historial vacío | 204; historial vacío | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
80 passed, 1 xfailed, 33 warnings in 11.58s
```

## 4. Riesgos y reversión

- **Riesgos:** Si R2 falla al borrar, la foto queda huérfana y la limpia `purgar_fotos_huerfanas` (SCRUM-640).
- **Cómo revertir:** `git revert` del squash. Los datos borrados no se recuperan (es el comportamiento pedido).

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-454 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR