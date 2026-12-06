# SCRUM-457 · asistente de alimentación con contexto propio y filtro de temas

| Campo | Valor |
|---|---|
| Historia | [SCRUM-457](https://desarrollowebleo.atlassian.net/browse/SCRUM-457) · [HU-63] Conversar con el asistente de IA sobre mi alimentación |
| Subtareas | T-152 (SCRUM-597), T-153 (SCRUM-598) |
| Rama → base | `feature/SCRUM-457-asistente-ia` → `feature/SCRUM-737-texto-ia` (usa `app/llm.py`) |
| Pull Request | #<número> |
| Autor / Revisor | Estefanía López / Por asignar |
| Fecha | 2026-12-05 |

## 1. Qué cambió

**Resumen:** nuevo `POST /v1/asistente/responder` en el servicio de IA. El endpoint del backend que lo usa
(`POST /api/v1/asistente`) está en SCRUM-739.

| Criterio de HU-63 | Cómo se cumple | Prueba |
|---|---|---|
| Responde con mi perfil y mis calorías del día, sin datos de otros | El backend manda en cada petición solo el perfil y las comidas de las últimas 24 h de quien pregunta; el servicio no guarda nada | `test_responde_con_el_perfil_y_las_comidas_del_dia` y, en el backend, `test_asistente_manda_solo_el_contexto_de_quien_pregunta` |
| Rechaza o redirige lo ajeno a nutrición y actividad | Paso 1: Qwen clasifica `{"en_tema": …}`; si no está en tema (o la clasificación no se puede leer) se responde un texto fijo de redirección sin generar nada | `test_pregunta_fuera_de_tema_se_redirige_sin_generar`, `test_clasificacion_ilegible_*` |
| Si se guardan las conversaciones, en PostgreSQL | **No se guardan** (decisión de privacidad); el criterio es condicional | — |

Reglas del prompt: nunca recomendar comer menos ni compensar con restricción (RN-01 a RN-03), no diagnosticar y
remitir a un profesional ante síntomas o una relación difícil con la comida.

**Tipo de cambio:** funcionalidad nueva. **Dependencias:** ninguna nueva. **Configuración:** la de SCRUM-737 (`IA_LLM`).

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `ia-service/app/asistente/{esquemas,servicio,router}.py` | A | Contrato, clasificación + respuesta, endpoint |
| `ia-service/app/llm.py` | M | El modelo falso también clasifica temas (por palabras clave) |
| `ia-service/app/main.py` | M | Registra el router; versión 0.2.0 |
| `ia-service/tests/test_asistente.py` | A | 9 pruebas |

## 3. Pruebas y resultados

| Comando | Resultado |
|---|---|
| `ruff check . && ruff format --check .` | ✅ |
| `pytest -q -m "not regresion"` | ✅ 113 passed |

Manual (2026-12-05, con el backend de SCRUM-739): «¿Cuántas calorías llevo hoy?» → `enTema: true`; «¿Quién ganó el
partido?» → `enTema: false` con el texto de redirección.

## 4. Riesgos y reversión

- **Riesgos:** la calidad de la respuesta depende de Qwen3-4B; probar con preguntas reales antes de abrirlo.
- **Privacidad:** ni el mensaje ni el perfil se registran en logs (`test_no_registra_mensajes_ni_datos`).
- **Cómo revertir:** `git revert <sha>`.
