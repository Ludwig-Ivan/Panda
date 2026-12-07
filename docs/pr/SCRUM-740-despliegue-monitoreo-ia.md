# SCRUM-740 · logs sin datos personales, métricas, alertas, prueba de carga y ADR del host

| Campo | Valor |
|---|---|
| Historia | [SCRUM-740](https://desarrollowebleo.atlassian.net/browse/SCRUM-740) · [HU-87] Desplegar y monitorear el servicio de IA |
| Subtareas | T-226 (SCRUM-764), T-227 (SCRUM-765), T-228 (SCRUM-766), T-229 (SCRUM-767) |
| Rama → base | `feature/SCRUM-740-despliegue-monitoreo-ia` → `feature/SCRUM-457-asistente-ia` |
| Pull Request | #<número> |
| Autor / Revisor | Estefanía López / Por asignar |
| Fecha | 2026-12-05 |

## 1. Qué cambió

| Criterio de HU-87 | Estado | Evidencia |
|---|---|---|
| ADR con el host del servicio (GPU o CPU) | ✅ Propuesto: CPU para la visión, LLM en Ollama aparte; se acepta tras medir Qwen en el host | `ia-service/docs/adr/ADR-IA-01-host-del-servicio.md` |
| Corre en Staging y Producción en red privada | 🟡 Configuración lista (`deploy/docker-compose.prod.yml`, sin puertos publicados); falta levantarlo en los servidores | — |
| Logs sin datos personales | ✅ JSON por línea con la plantilla de la ruta; sin cuerpos, fotos, textos, query strings ni API key; `--no-access-log` | `tests/test_observabilidad.py` |
| Alertas si `/ready` falla o 5xx > 5 % en 5 min | ✅ `deploy/prometheus/alertas.yml` (+ p95 de visión > 10 s) | `promtool test rules` en la CI |
| Prueba de carga y p95 registrada | ✅ 10 usuarios: p95 de visión 3.02 s y de actividad 52 ms, 0 % de errores (2 vCPU) | `reports/carga_*.json` |

**Tipo de cambio:** infraestructura y CI. **Dependencias:** `prometheus-client>=0.21`. **Configuración:**
`LOG_FORMATO=json` (por defecto en la imagen).

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `ia-service/app/observabilidad.py` | A | Formato JSON, middleware de métricas y logs, `GET /metrics`, request id |
| `ia-service/app/main.py`, `Dockerfile` | M | Usa la observabilidad; `--no-access-log` |
| `ia-service/deploy/docker-compose.prod.yml` | A | Servicio de IA + Ollama + Prometheus en la red `panda-ia-privada` |
| `ia-service/deploy/prometheus/{prometheus,alertas,alertas_test}.yml` | A | Scrape, 3 alertas y su prueba |
| `ia-service/scripts/prueba_carga.py`, `reports/` | A | T-229 y sus resultados |
| `ia-service/docs/adr/ADR-IA-01-host-del-servicio.md` | A | T-226 |
| `ia-service/README.md` | M | Rutas nuevas, LLM, logs, métricas y despliegue |
| `.github/workflows/ia-ci.yml` | M | Revisa y prueba las alertas con `promtool` |
| `ia-service/tests/test_observabilidad.py` | A | 6 pruebas |

## 3. Pruebas y resultados

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ |
| `pytest -q -m "not regresion"` | ✅ 119 passed |
| `promtool check rules` / `promtool test rules` | ✅ 3 reglas / SUCCESS |
| `promtool check config` | ✅ |

Prueba de carga (2026-12-05) con un modelo de la misma arquitectura y tamaño que `best.pt` (375 MB) y pesos
aleatorios, en 2 vCPU sin GPU:

| Ruta | Usuarios | p50 | p95 | p99 | Errores |
|---|---|---|---|---|---|
| `/v1/vision/estimar` | 1 | 240 ms | 304 ms | — | 0 % |
| `/v1/vision/estimar` | 10 | 2.39 s | 3.02 s | 3.33 s | 0 % |
| `/v1/actividad/calcular` | 10 | — | 52 ms | — | 0 % |

## 4. Riesgos y reversión

- **Riesgos:** falta medir Qwen en el host real (puede requerir GPU para Ollama); `/metrics` no tiene autenticación y
  solo debe exponerse en la red privada.
- **Cómo revertir:** `git revert <sha>`.
