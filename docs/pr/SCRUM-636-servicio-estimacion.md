# SCRUM-636 · servicio de estimación con mapeo al catálogo

| Campo | Valor |
|---|---|
| Historia | [SCRUM-636](https://desarrollowebleo.atlassian.net/browse/SCRUM-636) · Orquestar la estimación: mapear al catálogo y calcular las calorías |
| Subtareas | T-196, T-197, T-198 |
| Rama → base | `feature/SCRUM-636-servicio-estimacion` → `develop` |
| Pull Request | #27 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** `EstimationService`: llama al proveedor, filtra salidas inválidas o de baja confianza, mapea al catálogo y calcula kcal y rangos.

**Por qué:** RF-03 a RF-06, AD-06 (las kcal las calcula Panda, no el modelo), RNF-CU-05 (se guarda la estimación original).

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
| `backend/panda/estimacion/services.py` | A | Servicio de estimación |
| `backend/tests/estimacion/test_servicio.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `docs/prs/SCRUM-636-servicio-estimacion.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 63 passed, 1 xfailed en 11.42 s |
| `coverage report --include="panda/dominio/*"` | no data report |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_calcula_con_el_catalogo` (`tests/estimacion/test_servicio.py`) | Calcula con el catálogo | ✅ |
| `test_usa_la_kcal_de_la_ia_solo_si_no_hay_coincidencia` (`tests/estimacion/test_servicio.py`) | Usa la kcal de la ia solo si no hay coincidencia | ✍️ ✅/❌ |
| `test_descarta_confianza_baja_y_salidas_absurdas` (`tests/estimacion/test_servicio.py`) | Descarta confianza baja y salidas absurdas | ✍️ ✅/❌ |
| `test_conserva_la_respuesta_original` (`tests/estimacion/test_servicio.py`) | Conserva la respuesta original | ✅ |
| `test_proveedor_caido_responde_503` (`tests/estimacion/test_servicio.py`) | Proveedor caido responde 503 | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Punto de control 12 | `EstimationService().estimar(<webp 800×600>)` con el fake | `RangoKcal(total=450, min=350, max=560)`, ambos items con fuente `catalogo` | `RangoKcal(total=450, min=350, max=560)`, ambos items con fuente `catalogo` | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
63 passed, 1 xfailed, 16 warnings in 11.42s
```

## 4. Riesgos y reversión

- **Riesgos:** Si el catálogo no contiene un alimento detectado y el modelo no da `kcal100gEstimada`, el item se descarta (queda en logs como `alimento_no_encontrado`).
- **Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-636 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR