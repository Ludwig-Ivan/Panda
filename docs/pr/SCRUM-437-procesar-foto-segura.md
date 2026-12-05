# SCRUM-437 · validar la foto por contenido, quitar exif y recodificar a webp

| Campo | Valor |
|---|---|
| Historia | [SCRUM-437](https://desarrollowebleo.atlassian.net/browse/SCRUM-437) · Proteger los datos personales enviados al proveedor |
| Subtareas | T-067, T-068, T-236, T-237 |
| Rama → base | `feature/SCRUM-437-procesar-foto-segura` → `develop` |
| Pull Request | #26 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** `procesar_foto`: valida por contenido (no por extensión), corrige la orientación, quita EXIF y re-codifica a WebP ≤ 1280 px.

**Por qué:** RF-02, RNF-SG-05 y RNF-SG-09 (al proveedor solo llega la imagen limpia, RI-S-09).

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
| `backend/panda/estimacion/imagenes.py` | A | RF-02, RNF-SG-05, RNF-SG-09: valida por contenido, quita EXIF y re-codifica a WebP. |
| `backend/tests/estimacion/test_imagenes.py` | A | Pruebas de esta historia (bloque de cierre de la guía) |
| `docs/prs/SCRUM-437-procesar-foto-segura.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 58 passed, 1 xfailed en 14.87 s |
| `coverage report --include="panda/dominio/*"` | no data found |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | N/A (el contrato OpenAPI se activa con SCRUM-428) |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_quita_exif_respeta_la_orientacion_y_reduce` (`tests/estimacion/test_imagenes.py`) | Quita exif respeta la orientación y reduce | ✅ |
| `test_rechaza_imagen_pequena` (`tests/estimacion/test_imagenes.py`) | Rechaza imagen pequeña | ✅ |
| `test_rechaza_texto_disfrazado_de_jpg` (`tests/estimacion/test_imagenes.py`) | Rechaza texto disfrazado de jpg | ✅ |
| `test_rechaza_archivos_de_mas_de_10_mb` (`tests/estimacion/test_imagenes.py`) | Rechaza archivos de más de 10 mb | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | EXIF | Procesar un JPEG con GPS en EXIF | El WebP resultante no tiene EXIF | El WebP resultante no tiene EXIF | ✅ |
| 2 | Archivo falso | `.txt` renombrado a `.jpg` | `FormatoNoSoportado` (415) | `FormatoNoSoportado` (415) | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
58 passed, 1 xfailed, 16 warnings in 14.87s
```

## 4. Riesgos y reversión

- **Riesgos:** Imágenes muy grandes consumen memoria al decodificar; `MAX_IMAGE_PIXELS = 40 M` las corta.
- **Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-437 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR