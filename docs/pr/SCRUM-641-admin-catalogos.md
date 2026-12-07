# SCRUM-641 · admin de catálogos con 2fa y sin datos personales

| Campo | Valor |
|---|---|
| Historia | [SCRUM-641](https://desarrollowebleo.atlassian.net/browse/SCRUM-641) · Configurar el Django Admin de catálogos con 2FA |
| Subtareas | T-216, T-217, T-218, T-219 |
| Rama → base | `feature/SCRUM-641-admin-catalogos` → `develop` |
| Pull Request | #46 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-06 |

## 1. Qué cambió

**Resumen:** Django Admin solo con catálogos (sin datos personales), desactivar en lugar de borrar, y TOTP obligatorio para el staff en producción.

**Por qué:** AD-13, RNF-SG-08, RD-09.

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
| Configuración | Sí | `ADMIN_URL` (no predecible en Producción) y `ADMIN_REQUIERE_OTP` |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/catalogos/admin.py` | A | Registrar solo catálogos |
| `backend/panda/comun/admin.py` | A | RNF-SG-08: el admin solo muestra catálogos. Se retiran los modelos de terceros que guardan datos de usuarios. |
| `backend/panda/identidad/management/commands/crear_totp_staff.py` | A | 2FA para el staff |
| `backend/tests/admin/test_admin.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `docs/prs/SCRUM-641-admin-catalogos.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** `ADMIN_URL` (no predecible en Producción) y `ADMIN_REQUIERE_OTP`

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✍️ ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 122 passed, 1 xfailed, 51 warnings in 8.05s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | ✅ exit 0 |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_admin_solo_expone_catalogos` (`tests/admin/test_admin.py`) | Admin solo expone catálogos | ✅ |
| `test_los_catalogos_no_se_borran_desde_el_admin` (`tests/admin/test_admin.py`) | Los catálogos no se borran desde el admin | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Admin | Entrar a `/admin-dev/` con un superusuario | Solo aparecen Alimentos y Actividades | Solo aparecen Alimentos y Actividades | ✅ |
| 2 | Borrado | Intentar borrar un alimento | La acción no existe; solo «Desactivar» | La acción no existe; solo «Desactivar» | ✅ |
| 3 | TOTP | `crear_totp_staff <correo>` | Imprime una URL `otpauth://` | Imprime una URL `otpauth://` | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
122 passed, 1 xfailed, 51 warnings in 8.05s
```

## 4. Riesgos y reversión

- **Riesgos:** Con `ADMIN_REQUIERE_OTP=true`, un integrante sin dispositivo TOTP no puede entrar: crearlo antes del primer despliegue.
- **Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-641 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR