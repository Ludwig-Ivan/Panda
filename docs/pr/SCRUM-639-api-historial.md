# SCRUM-639 · historial paginado, confirmación, foto firmada y exportación

| Campo | Valor |
|---|---|
| Historia | [SCRUM-639](https://desarrollowebleo.atlassian.net/browse/SCRUM-639) · Exponer la API de historial, detalle, foto y exportación |
| Subtareas | T-207, T-208, T-209, T-210, T-211 |
| Rama → base | `feature/SCRUM-639-api-historial` → `develop` |
| Pull Request | #38 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** Historial paginado por cursor con filtros, confirmación de comidas, URL firmada de la foto y exportación de todos los datos en JSON.

**Por qué:** RF-15, RF-16, RNF-CU-02 (exportación), API §4 y ajuste de `?redirect=false` (0.4).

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
| `backend/panda/identidad/views.py` | M | Continuación |
| `backend/panda/identidad/urls.py` | M | Versión final |
| `backend/panda/comidas/services.py` | M | Servicio de comidas |
| `backend/panda/comidas/serializers.py` | M | Serializers |
| `backend/panda/comidas/views.py` | M | Vistas |
| `backend/tests/api/test_historial_y_exportacion.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `backend/tests/api/test_comidas.py` | M | Pruebas del Paso 17.4 que cubren esta historia |
| `docs/prs/SCRUM-639-api-historial.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:**
-`GET /api/v1/comidas?limit&desde&hasta&estado&cursor` → `{data, meta:{limit, nextCursor}}`; 400 cursor inválido
-`PATCH /api/v1/comidas/{id}` (`estado: confirmada`, `consumidaAt`) → 200; 400 si la fecha es futura
-`GET /api/v1/comidas/{id}/foto` → 302 a URL prefirmada (10 min); `?redirect=false` → `{url, expiraEn}`
-`GET /api/v1/usuarios/me/exportacion` → JSON descargable
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 77 passed, 1 xfailed en 9.01 s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_foto_en_json_para_etiquetas_img` (`tests/api/test_historial_y_exportacion.py`) | Foto en json para etiquetas img | ✅ |
| `test_exportacion_incluye_las_comidas` (`tests/api/test_historial_y_exportacion.py`) | Exportación incluye las comidas | ✅ |
| `test_historial_solo_confirmadas_y_paginado` (`tests/api/test_comidas.py`) | Historial solo confirmadas y paginado | ✅ |
| `test_detalle_sin_consultas_n_mas_1` (`tests/api/test_comidas.py`) | Detalle sin consultas n más 1 | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Historial | Confirmar una comida y `GET /comidas?limit=1` | 1 elemento; `meta.limit = 1` | 1 elemento; `meta.limit = 1` | ✅ |
| 2 | Foto | `GET /comidas/{id}/foto?redirect=false` | `{url, expiraEn: 600}` | `{url, expiraEn: 600}` | ✅ |
| 3 | Exportación | `GET /usuarios/me/exportacion` | `Content-Disposition: attachment; filename="panda-mis-datos.json"` | `Content-Disposition: attachment; filename="panda-mis-datos.json"` | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
77 passed, 1 xfailed, 30 warnings in 9.01s
```

## 4. Riesgos y reversión

- **Riesgos:** El detalle debe mantenerse en ≤ 4 consultas (`test_detalle_sin_consultas_n_mas_1`).
- **Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-639 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR