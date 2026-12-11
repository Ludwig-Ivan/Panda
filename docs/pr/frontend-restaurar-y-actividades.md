# Frontend · restaurar archivos borrados y desplegable de actividades

| Campo | Valor |
|---|---|
| Historia | Sin historia SCRUM asignada (corrección del merge #72 y ajuste de la vista de comidas) |
| Subtareas | — |
| Rama → base | `fix/frontend-restaurar-y-actividades` → `main` |
| Pull Request | Pendiente |
| Autor / Revisor | — |
| Fecha | 2026-12-10 |

## 1. Qué cambió

**Resumen:** Se restaura el frontend que borró el merge develop-main (#72). En la tarjeta de cada comida se quitan el nombre del platillo, el tipo de comida y la hora, y se agrega un desplegable con las actividades recomendadas y su tiempo.

**Por qué:** Después del merge #72 el frontend de `develop` no compilaba: faltaban `main.jsx`, `index.html` y las páginas que `App.jsx` importa. Además, se pidió que la tarjeta de la comida no muestre el nombre ni la hora y que muestre las actividades con su tiempo.

**Tipo de cambio:**

- [x] Funcionalidad nueva
- [x] Corrección de un bug
- [ ] Refactor sin cambio de comportamiento
- [ ] Solo pruebas
- [ ] Infraestructura o CI
- [ ] Documentación

**Impacto en contratos:**

| Área | ¿Cambia? | Detalle |
|---|---|---|
| API (`openapi.yaml`) | No | Usa `GET /comidas/{id}` (campo `recomendacion`), que ya existía |
| Base de datos | No | — |
| Configuración | No | — |
| Dependencias | No | — |

## 2. Dónde cambió

| Archivo | Cambio | Descripción |
|---|---|---|
| `frontend/` (44 archivos) | A | Se restauran desde la versión del PR #70: `main.jsx`, `index.html`, `PublicLayout`, `Login`, `Forgot`, `Legal`, `Analizando`, páginas de `ajustes/`, pasos del onboarding, imágenes y configuración |
| `frontend/src/pages/meal/Describir.jsx` | M | Había quedado vacío tras el merge #72; se restaura |
| `frontend/src/pages/Home.jsx` | M | La tarjeta de "Comidas de hoy" ya no muestra nombre, tipo de comida ni hora; muestra foto, kcal, macros y el desplegable de actividades |
| `frontend/src/pages/Home.module.css` | M | Estilos de la tarjeta con el desplegable |
| `frontend/src/components/SelectorActividad.jsx` | M | Nuevo modo `compacto`: solo el desplegable "actividad — tiempo" y el tiempo de la actividad elegida |
| `frontend/src/styles.css` | M | Estilos del modo compacto |
| `frontend/src/pages/Historial.jsx` | M | Se quita la hora de cada comida y se corrige la codificación (acentos) |
| `docs/pr/frontend-restaurar-y-actividades.md` | A | Este documento |

**Migraciones:** Ninguna
**Endpoints:** Ninguno
**Variables de entorno:** Ninguna

## 3. Pruebas y resultados

### 3.1 Automáticas

| Comando | Resultado |
|---|---|
| `cd frontend && npm run build` | ✅ built in 2.28s |

**Pruebas nuevas o modificadas:** Ninguna (el frontend no tiene suite de pruebas).

### 3.2 Manuales

| # | Caso | Pasos | Esperado | Obtenido | ✅ / ❌ |
|---|---|---|---|---|---|
| 1 | Compilación | `npm run build` | Sin errores de importación | Compila sin errores | ✅ |
| 2 | Tarjeta de comida | Registrar una comida con foto y volver a Inicio | Sin nombre, tipo ni hora; desplegable con actividades y tiempo | Pendiente: no se probó con backend porque Docker no estaba corriendo | — |
| 3 | Historial | Abrir `/historial` | Sin hora en cada comida; acentos correctos | Pendiente | — |

### 3.3 Evidencia

```text
✓ built in 2.28s
```

## 4. Riesgos y reversión

- **Riesgos:** La rama sale de `develop`; contra `main` también trae los commits de `develop` que aún no están en `main`. La tarjeta de Inicio hace una petición `GET /comidas/{id}` por comida para cargar las actividades.
- **Cómo revertir:** `git revert` del squash.

## 5. Checklist del PR (Definition of Done)

- [ ] El título del PR y los commits siguen `tipo(alcance): SCRUM-<n> descripción` — sin historia SCRUM asignada
- [ ] Una sola historia en la rama; base `develop` — la base elegida es `main`
- [ ] Hay pruebas para el comportamiento nuevo y toda la suite está en verde — el frontend no tiene suite; solo compilación
- [x] `openapi.yaml` regenerado si cambió un serializer o una vista — no aplica
- [x] Migraciones creadas en el mismo commit que su modelo — no aplica
- [x] `.env.example` actualizado si hay variables nuevas — no aplica
- [x] Sin secretos ni datos personales en el código, los logs ni este documento
- [ ] Subtareas de Jira en *En revisión* y enlazadas al PR — no aplica
