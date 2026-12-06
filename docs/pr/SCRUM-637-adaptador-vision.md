# SCRUM-637 · adaptador del proveedor de visión elegido en la PoC

| Campo | Valor |
|---|---|
| Historia | [SCRUM-637](https://desarrollowebleo.atlassian.net/browse/SCRUM-637) · [HU-74] Implementar el adaptador real del proveedor de visión |
| Subtareas | T-199 (SCRUM-694), T-200 (SCRUM-695), T-201 (SCRUM-696), T-202 (SCRUM-697) · decisión de SCRUM-768 |
| Rama → base | `feature/SCRUM-637-adaptador-vision` → `develop` |
| Pull Request | #<número> |
| Autor / Revisor | Estefanía López / Iván |
| Fecha | 2026-12-05 |
| Guía de Desarrollo del Backend | Fase 12, Paso 12.6 |

## 1. Qué cambió

**Resumen:** `IAPropiaVisionProvider` llama al servicio de IA y cumple el contrato `VisionProvider`; `fabrica.py`
elige el proveedor con `VISION_PROVIDER=fake|ia_propia` y lo envuelve con `ProveedorResiliente`.

| Criterio de HU-74 | Cómo se cumple | Prueba |
|---|---|---|
| Vive en `estimacion/adaptadores/ia_propia.py` y cumple el contrato | ✅ | `test_mapea_los_totales_a_un_platillo_estimado` |
| Cliente httpx compartido, `POST /v1/vision/estimar`, `X-API-Key`, timeout de 10 s | ✅ `httpx.Client` compartido por proceso (ver nota) y `timeout = min(presupuesto, 10 s)` | mismo, revisa URL, header, campo `foto` y timeout |
| Timeout, 429 y 5xx → transitorio; JSON inválido o autenticación → permanente | ✅ también los 413/415/422 son permanentes | `test_errores_transitorios`, `test_errores_permanentes` |
| No calcula kcal, no guarda la imagen ni escribe en la BD | ✅ solo traduce la respuesta | — |
| Se activa con `VISION_PROVIDER=ia_propia`, `VISION_API_KEY` e `IA_SERVICE_URL`; pruebas sin red | ✅ `ImproperlyConfigured` si faltan; `httpx.MockTransport` | `test_requiere_configuracion`, `test_fabrica_usa_el_alias` |

**Nota (criterio 2):** pide `httpx.AsyncClient`, pero el backend es Django síncrono (gunicorn gthread) y
`VisionProvider.identificar` es síncrono. Se usa `httpx.Client` compartido, con el mismo pool de conexiones.

**SCRUM-768 (formato de respuesta):** se implementa la opción A **sin cambiar el contrato**: los totales del modelo
se entregan como un solo `AlimentoDetectado` «Platillo (estimado por foto)», con `gramos` = masa,
`kcal_100g_estimada` = kcal ÷ masa × 100 y `confianza` = 1 − %MAE (0.83). Detalle y pendientes en la sección 6 de
`ia-service/docs/contrato-vision.md`. **Necesita la aprobación de Iván.**

**Impacto en contratos:**

| Área | ¿Cambia? | Detalle |
|---|---|---|
| API | No | — |
| Base de datos | No | — |
| Configuración | Sí | `VISION_PROVIDER` acepta los alias `fake` (por defecto) e `ia_propia`; nuevas `IA_SERVICE_URL` y `VISION_API_KEY` |
| Dependencias | Sí | `httpx>=0.27,<1` |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `backend/panda/estimacion/adaptadores/ia_propia.py` | A | Adaptador (T-199, T-200) |
| `backend/panda/estimacion/fabrica.py` | A | Selección del proveedor y resiliencia (T-201) |
| `backend/config/settings/base.py`, `.env.example` | M | Variables de visión |
| `backend/requirements/base.txt` | M | httpx |
| `backend/tests/estimacion/test_ia_propia.py` | A | 21 pruebas con respuestas grabadas, sin red (T-202) |
| `ia-service/docs/contrato-vision.md` | M | Decisión propuesta de SCRUM-768 |

## 3. Pruebas y resultados

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ |
| `mypy panda config` | ✅ Success |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `pytest -q` | ✅ 75 passed, 1 xfailed (el xfail ya existía: T-138) |

Manual (2026-12-05): `fabrica.proveedor_vision().identificar(webp, 13)` contra el servicio de IA real con un modelo
de tamaño completo respondió en 312 ms; una foto de 300×200 dio `ErrorVisionPermanente` (422) sin reintento.

## 4. Riesgos y reversión

- **Riesgos:** si la decisión de SCRUM-768 cambia, solo cambia `_a_resultado()`.
- **Cómo revertir:** `git revert <sha>`; con `VISION_PROVIDER=fake` se vuelve al simulado sin desplegar.

## 5. Pendiente

- T-201: poner `VISION_PROVIDER=ia_propia`, `IA_SERVICE_URL` y `VISION_API_KEY` en Staging.
- SCRUM-636 (Ludwig): `EstimationService` debe usar `fabrica.proveedor_vision()`.
