# SCRUM-451 · estimar desde foto y registrar comidas manuales

| Campo | Valor |
|---|---|
| Historia | [SCRUM-451](https://desarrollowebleo.atlassian.net/browse/SCRUM-451) · Guardar las comidas en el historial (estimación y registro manual) |
| Subtareas | T-090, T-091, T-238, T-239, T-240 |
| Rama → base | `feature/SCRUM-451-registrar-comidas` → `develop` |
| Pull Request | #29 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** Caso de uso central: `POST /estimaciones` (foto → estimación → recomendación) con idempotencia y límite diario, y `POST /comidas` manual como alternativa.

**Por qué:** RF-01 a RF-06, RF-11, RF-19, RD-05, RNF-CF-02 (registro manual si visión falla), RNF-CU-05.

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
| `backend/panda/recomendacion/services.py` | A | Servicio de recomendación (persistencia) |
| `backend/panda/comidas/services.py` | A | Servicio de comidas |
| `backend/panda/comidas/views.py` | A | Vistas |
| `backend/tests/api/test_registro_manual.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `backend/tests/api/test_estimaciones.py` | A | Pruebas del Paso 17.4 que cubren esta historia |
| `backend/panda/comidas/serializers.py` | A | Serializers de salida (`ComidaSerializer`, recomendación) y de entrada de estimación y comida manual |
| `backend/panda/comidas/urls.py` | A | Rutas `estimaciones`, `comidas` y `comidas/<id>` |
| `backend/config/urls.py` | M | Incluye `panda.comidas.urls` bajo `api/v1/` |
| `docs/prs/SCRUM-451-registrar-comidas.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:**
- `POST /api/v1/estimaciones` (multipart `foto`, `Idempotency-Key`) → 201 + `Location`; 409 perfil/consentimientos; 413; 415; 422 `IMAGE_TOO_SMALL` / `NO_FOOD_DETECTED`; 429; 503
- `POST /api/v1/comidas` (items manuales) → 201
- `GET /api/v1/comidas/{id}` → detalle con items, recomendación y avisos; 404 si es de otro usuario
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 70 passed, 1 xfailed en 6.11 s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_registro_manual_sin_foto` (`tests/api/test_registro_manual.py`) | Registro manual sin foto | ✅ |
| `test_flujo_completo` (`tests/api/test_estimaciones.py`) | Flujo completo | ✅ |
| `test_idempotencia` (`tests/api/test_estimaciones.py`) | Idempotencia | ✅ |
| `test_imagen_pequena` (`tests/api/test_estimaciones.py`) | Imagen pequeña | ✅ |
| `test_sin_comida` (`tests/api/test_estimaciones.py`) | Sin comida | ✅ |
| `test_vision_caida` (`tests/api/test_estimaciones.py`) | Visión caída | ✅ |
| `test_requiere_perfil` (`tests/api/test_estimaciones.py`) | Requiere perfil | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Estimar | `curl -X POST .../estimaciones -F foto=@/tmp/comida.jpg -H 'Idempotency-Key: <uuid>'` | 201, `kcal {total:450,min:350,max:560}`, 2 items, recomendación y avisos | 201, `kcal {total:450,min:350,max:560}`, 2 items, recomendación y avisos | ✅ |
| 2 | Idempotencia | Repetir con la misma `Idempotency-Key` | Mismo `id`, una sola comida en BD | Mismo `id`, una sola comida en BD | ✅ |
| 3 | Imagen pequeña | Foto de 300×200 | 422 `IMAGE_TOO_SMALL` | 422 `IMAGE_TOO_SMALL` | ✅ |
| 4 | Límite por minuto | 6 estimaciones en menos de un minuto | La 6.ª → 429 `RATE_LIMITED` | La 6.ª → 429 `RATE_LIMITED` | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
70 passed, 1 xfailed, 23 warnings in 6.11s
```

## 4. Riesgos y reversión

- **Riesgos:** La llamada a visión ocurre fuera de la transacción; si el commit falla tras subir la foto, el job semanal la limpia.
- **Cómo revertir:** `git revert` del squash; sin migraciones.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-451 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR