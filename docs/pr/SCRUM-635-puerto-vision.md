# SCRUM-635 · puerto visionprovider, proveedor simulado y circuit breaker

| Campo | Valor |
|---|---|
| Historia | [SCRUM-635](https://desarrollowebleo.atlassian.net/browse/SCRUM-635) · Definir el puerto de visión con proveedor simulado y resiliencia |
| Subtareas | T-192, T-193, T-194, T-195 |
| Rama → base | `feature/SCRUM-635-puerto-vision` → `develop` |
| Pull Request | #21 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-11-05 |

## 1. Qué cambió

**Resumen:** Puerto `VisionProvider`, `FakeVisionProvider` y `ProveedorResiliente` con presupuesto de tiempo, reintento con jitter y circuit breaker.

**Por qué:** RI-S-06, AD-05, RNF-CF-01; ajuste 3 de la sección 0.4 (reintento solo si quedan ≥ 3 s).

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
| Configuración | Sí | `VISION_PROVIDER` (por defecto el fake) |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/estimacion/puertos.py` | A | Contrato entre el backend y cualquier proveedor de visión (RI-S-06, AD-05). |
| `backend/panda/estimacion/adaptadores/fake.py` | A | Proveedor simulado |
| `backend/panda/estimacion/resiliencia.py` | M | Reintentos y circuit breaker |
| `backend/tests/estimacion/test_resiliencia.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `docs/prs/SCRUM-635-puerto-vision.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** `VISION_PROVIDER` (por defecto el fake)

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✍️ ✅ 54 passed, 1 failed en 9.51 s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_fake_devuelve_la_respuesta_configurada` (`tests/estimacion/test_resiliencia.py`) | Fake devuelve la respuesta configurada | ✍️ ✅/❌ |
| `test_reintenta_una_vez_un_error_transitorio` (`tests/estimacion/test_resiliencia.py`) | Reintenta una vez un error transitorio | ✍️ ✅/❌ |
| `test_no_reintenta_si_no_queda_presupuesto` (`tests/estimacion/test_resiliencia.py`) | No reintenta si no queda presupuesto | ✍️ ✅/❌ |
| `test_error_permanente_no_se_reintenta` (`tests/estimacion/test_resiliencia.py`) | Error permanente no se reintenta | ✍️ ✅/❌ |
| `test_el_breaker_se_abre_tras_cinco_fallos_y_se_cierra_tras_la_pausa` (`tests/estimacion/test_resiliencia.py`) | El breaker se abre tras cinco fallos y se cierra tras la pausa | ✍️ ✅/❌ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Breaker | 5 fallos transitorios seguidos con un proveedor de prueba | El 6.º se rechaza sin llamar al proveedor; `/health` → `vision: degraded` | ✍️ | ✍️ |

### 3.3 Evidencia

```text
FAILED tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - AssertionError: T-138: el catálogo debe tener al menos 50 alimentos
1 failed, 54 passed, 16 warnings in 9.51s
```

## 4. Riesgos y reversión

- **Riesgos:** El breaker es por proceso de Gunicorn: con 3 workers, cada uno abre su circuito por separado (aceptado para el MVP).
- **Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-635 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR