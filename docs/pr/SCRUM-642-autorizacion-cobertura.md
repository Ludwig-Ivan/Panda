# SCRUM-642 · pruebas idor y umbral de cobertura del dominio

| Campo | Valor |
|---|---|
| Historia | [SCRUM-642](https://desarrollowebleo.atlassian.net/browse/SCRUM-642) · Asegurar la autorización (IDOR) y el umbral de cobertura del backend |
| Subtareas | T-220, T-221, T-222 |
| Rama → base | `test/SCRUM-642-autorizacion-cobertura` → `develop` |
| Pull Request | #48 |
| Autor / Revisor | Ludwig Iván Ortiz Sierra |
| Fecha | 2026-12-6 |

## 1. Qué cambió

**Resumen:** Pruebas de autorización (IDOR) en todos los recursos de comidas y umbral de cobertura ≥ 80 % de `panda/dominio` en la CI.

**Por qué:** RNF-SG-02 (cada usuario solo ve lo suyo), RNF-CF-04 y RNF-MA-03 (≥ 80 % en el dominio).

**Tipo de cambio:**

- [ ] Funcionalidad nueva
- [ ] Corrección de un bug
- [ ] Refactor sin cambio de comportamiento
- [x] Solo pruebas
- [x] Infraestructura o CI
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
| `backend/tests/api/test_autorizacion.py` | M | IDOR: un usuario nunca puede ver ni tocar recursos de otro (RNF-SG-02). |
| `.github/workflows/backend-ci.yml` | M | En la raíz del repo |
| `docs/prs/SCRUM-642-autorizacion-cobertura.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ sin errores |
| `mypy panda config` | ✅ Success: no issues found |
| `pytest -q` | ✅ 126 passed, 1 xfailed, 53 warnings in 8.97s |
| `coverage report --include="panda/dominio/*"` | ✅ 96 % |
| `python manage.py makemigrations --check --dry-run` | ✅ No changes detected |
| `lint-imports` | ✅ 1 kept, 0 broken |
| `python manage.py spectacular --validate --fail-on-warn` | ✅ exit 0 |

**Pruebas nuevas o modificadas:**

| Prueba | Qué verifica | Resultado |
|---|---|---|
| `test_recursos_ajenos_responden_404` (`tests/api/test_autorizacion.py`) | Recursos ajenos responden 404 | ✅ |

### 3.2 Manuales (curl, Bruno o Swagger)

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Suite completa | `dc pytest --cov=panda --cov-report=term-missing` | Todo en verde | Todo en verde | ✅ |
| 2 | Umbral | `coverage report --include="panda/dominio/*" --fail-under=80` | ≥ 80 % | ≥ 80 % | ✅ |

### 3.3 Evidencia

```text
XFAIL tests/catalogos/test_cargar_catalogos.py::test_los_csv_del_repositorio_cumplen_las_restricciones - T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos.
126 passed, 1 xfailed, 53 warnings in 8.97s
```

## 4. Riesgos y reversión

- **Riesgos:** Activar `--fail-under=80` en la CI bloquea PR que bajen la cobertura del dominio.
- **Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

- [x] El título del PR y los commits siguen `tipo(alcance): SCRUM-642 descripción`
- [x] Una sola historia en la rama; base `develop`
- [x] Hay pruebas para el comportamiento nuevo y toda la suite está en verde
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo y revisadas con `sqlmigrate` — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [x] Subtareas de Jira en *En revisión* y enlazadas al PR