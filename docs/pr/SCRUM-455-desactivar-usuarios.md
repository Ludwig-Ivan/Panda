# SCRUM-455 · comando para desactivar cuentas y cerrar sus sesiones

| Campo | Valor |
|---|---|
| Historia | [SCRUM-455](https://desarrollowebleo.atlassian.net/browse/SCRUM-455) · Desactivar cuentas de usuario sin exponer datos personales |
| Subtareas | T-157, T-250 |
| Rama → base | `feature/SCRUM-455-desactivar-usuarios` → `develop` |
| Pull Request | #47 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-06 |

## 1. Qué cambió

**Resumen:** Comando `desactivar_usuario <correo> [--reactivar]`: desactiva o reactiva una cuenta y cierra sus sesiones sin mostrar datos personales.

**Por qué:** HU-64 redefinida (ajuste 12): administración de cuentas por terminal en lugar de pantalla, para no exponer datos en el admin (AD-13).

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
| API (`openapi.yaml`) | No | — |
| Base de datos | No | — |
| Configuración | No | — |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/identidad/management/commands/desactivar_usuario.py` | A | Comando `desactivar_usuario` |
| `backend/tests/admin/test_desactivar_usuario.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `docs/prs/SCRUM-455-desactivar-usuarios.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 125 passed, 1 xfailed, 52 warnings in 10.01s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | ✅ exit 0 |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_desactivar_cierra_sesiones_y_bloquea_el_login` (`tests/admin/test_desactivar_usuario.py`) | Desactivar cierra sesiones y bloquea el login | ✍️ ✅/❌ |
| `test_reactivar_la_cuenta` (`tests/admin/test_desactivar_usuario.py`) | Reactivar la cuenta | ✅ |
| `test_correo_inexistente` (`tests/admin/test_desactivar_usuario.py`) | Correo inexistente | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Desactivar | `dc python manage.py desactivar_usuario ana@ejemplo.com` | «Cuenta <id> desactivada»; su login → 401 y su refresh → 401 | «Cuenta <id> desactivada»; su login → 401 y su refresh → 401 | ✅ |
| 2 | Reactivar | `... --reactivar` | «Cuenta <id> reactivada»; puede volver a iniciar sesión | «Cuenta <id> reactivada»; puede volver a iniciar sesión | ✅ |
| 3 | No existe | Correo inexistente | `CommandError: No existe una cuenta con ese correo` | `CommandError: No existe una cuenta con ese correo` | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
125 passed, 1 xfailed, 52 warnings in 10.01s
```

## 4. Riesgos y reversión

- **Riesgos:** Solo quien tenga shell en Render puede ejecutarlo; queda registrado en los logs de la plataforma.
- **Cómo revertir:** `git revert` del squash; una cuenta desactivada se reactiva con `--reactivar`.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-455 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR