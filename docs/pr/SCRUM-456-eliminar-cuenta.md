# SCRUM-456 · eliminar la cuenta, sus tokens y sus fotos

| Campo | Valor |
|---|---|
| Historia | [SCRUM-456](https://desarrollowebleo.atlassian.net/browse/SCRUM-456) · Eliminar la cuenta y todos los datos |
| Subtareas | T-096, T-097, T-241 |
| Rama → base | `feature/SCRUM-456-eliminar-cuenta` → `develop` |
| Pull Request | #42 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** Eliminar la cuenta con confirmación de contraseña: borra todo en cascada, revoca tokens y borra las fotos de R2 tras el commit.

**Por qué:** RF-18, RNF-CU-02; ajuste 5 de la sección 0.4 (`OutstandingToken` es `SET_NULL`).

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
| API (`openapi.yaml`) | Sí | 1 operación nueva |
| Base de datos | No | — |
| Configuración | No | — |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/identidad/services.py` | M | Continuación |
| `backend/panda/identidad/views.py` | M | Continuación |
| `backend/panda/identidad/urls.py` | M | Versión final |
| `backend/tests/api/test_autorizacion.py` | A | Pruebas del Paso 17.4 que cubren esta historia |
| `docs/prs/SCRUM-456-eliminar-cuenta.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:**
- `DELETE /api/v1/usuarios/me` con `{password}` → 204 y borra la cookie; 403 si la contraseña no es correcta
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 81 passed, 1 xfailed en 7.54 s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_eliminar_cuenta_borra_todo` (`tests/api/test_autorizacion.py`) | Eliminar cuenta borra todo | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Contraseña incorrecta | `DELETE /usuarios/me` con otra contraseña | 403 | 403 | ✅ |
| 2 | Borrado | `DELETE /usuarios/me` con la correcta | 204; el usuario y sus comidas ya no existen | 204; el usuario y sus comidas ya no existen | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
81 passed, 1 xfailed, 34 warnings in 7.54s
```

## 4. Riesgos y reversión

- **Riesgos:** Irreversible por diseño. Comprobar en Staging que la foto desaparece del bucket (Punto de control 19).
- **Cómo revertir:** `git revert` del squash; las cuentas borradas no se recuperan.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-456 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR