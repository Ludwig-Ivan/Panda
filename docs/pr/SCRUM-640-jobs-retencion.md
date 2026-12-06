# SCRUM-640 · jobs de retención de borradores, fotos y tokens

| Campo | Valor |
|---|---|
| Historia | [SCRUM-640](https://desarrollowebleo.atlassian.net/browse/SCRUM-640) · Programar los jobs de retención de datos |
| Subtareas | T-212, T-213, T-214, T-215 |
| Rama → base | `feature/SCRUM-640-jobs-retencion` → `develop` |
| Pull Request | #44 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-06 |

## 1. Qué cambió

**Resumen:** Jobs de retención: purgar borradores de más de 24 h, fotos huérfanas en R2 y tokens expirados, más el usuario demo para desarrollo.

**Por qué:** RD-07 y política de retención (Architecture §5).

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
| Base de datos | Sí | Borra datos vencidos (sin cambios de esquema) |
| Configuración | No | — |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/comidas/management/commands/purgar_borradores.py` | A | Purgar borradores (diario, 03:00 hora de Ciudad de México = 09:00 UTC) |
| `backend/panda/comidas/management/commands/purgar_fotos_huerfanas.py` | A | Fotos huérfanas (semanal) |
| `backend/panda/identidad/management/commands/crear_usuario_demo.py` | A | Usuario de demostración (solo desarrollo) |
| `backend/tests/jobs/test_purgar_borradores.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `docs/prs/SCRUM-640-jobs-retencion.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 120 passed, 1 xfailed, 51 warnings in 7.24s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | ✅ exit 0 |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_purga_solo_borradores_de_mas_de_24_h` (`tests/jobs/test_purgar_borradores.py`) | Purga solo borradores de más de 24 h | ✍️ ✅/❌ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Borradores | `dc python manage.py purgar_borradores` | «Registros eliminados: N; fotos: M» | Registros eliminados: 0; fotos: 0» | ✅ |
| 2 | Huérfanas | `dc python manage.py purgar_fotos_huerfanas --dry-run` | «Se borrarían: N» sin borrar nada | «Se borrarían: 0» sin borrar nada | ✅ |
| 3 | Tokens | `dc python manage.py flushexpiredtokens` | Sin errores | Sin errores | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
120 passed, 1 xfailed, 51 warnings in 7.24s
```

## 4. Riesgos y reversión

- **Riesgos:** `purgar_fotos_huerfanas` sin `--dry-run` borra de R2: probarlo primero en Staging. Respeta subidas de la última hora.
- **Cómo revertir:** `git revert` del squash y pausar los Cron Jobs de Render.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-640 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR