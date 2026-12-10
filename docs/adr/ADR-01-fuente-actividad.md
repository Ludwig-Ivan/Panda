# ADR-01 · Fuente única del cálculo de actividad física: el dominio del backend, con el factor por edad de la IA

| Campo | Valor |
|---|---|
| **Estado** | Propuesto (pendiente de aprobación de Iván, T-276) |
| **Historia** | HU-94 (SCRUM-775) · T-275 (SCRUM-800) |
| **Autora** | Estefanía López Rivas |
| **Fecha** | 2026-12-07 |
| **Hallazgo que resuelve** | H12 de la *Guía de Integración Backend–IA*: dos motores de actividad dan minutos distintos para la misma comida |

## 1. Contexto

Panda calcula «cuánta actividad equivale a lo que comí» en **dos lugares** que no se hablan entre sí:

| Criterio | Ruta A · `panda/recomendacion` (backend) | Ruta B · `/v1/actividad/*` (servicio de IA) |
|---|---|---|
| Dónde vive la fórmula | `backend/panda/dominio/recomendacion.py` (`met-neto-v1`) | `ia-service/app/actividad/calculo.py` |
| Fórmula | `(MET − 1) × 3.5 × peso / 200` | `(MET − 1) × K × peso / 200`, con **K = 3.5 (< 60 años) o 2.7 (≥ 60)** |
| Usa la edad | **No** | Sí (compendio y factor K) |
| Catálogo | `backend/data/actividades_met.csv`: **6 actividades**, códigos del compendio anterior, editable en el admin con 2FA | Compendios 2024 de adultos (**95**) y adultos mayores (**99**), solo lectura |
| Reglas de seguridad | RN-01 a RN-03: intensidad según el nivel del perfil, máximo 90 min continuos, sesiones de 45 min, tope de 180 min y de 5 actividades, múltiplos de 5 | Solo avisos (vigorosa, fraccionar); no excluye ni ordena por idoneidad |
| Disponibilidad | Sin red: funciona con la IA caída (RNF-CF-02) | Depende del servicio de IA |
| Se guarda | Sí: `Recomendacion` + `RecomendacionItem` con `peso_kg_usado` y `formula_version` | No |
| Quién lo usa hoy | Pantalla **Recomendación** del frontend (`GET /comidas/{id}/recomendacion`), al confirmar la comida | `GET /api/v1/actividad/catalogo` y `POST /api/v1/actividad/calcular` del backend (HU-85). **El frontend no las llama** |

## 2. Medición

Perfil demo de `crear_usuario_demo`: **30 años, 70 kg, nivel moderado, sin actividades preferidas**. Tres comidas: **300, 650 y 1200 kcal**. Se repitió con **65 años** para ver el efecto del factor K. Los dos motores se ejecutaron con su propio código (`recomendar()` del backend y `calculo.minutos()` de la IA), no con una copia de la fórmula.

### 2.1 Las 3 primeras actividades que muestra cada ruta

| Comida | Ruta A · backend (30 años) | Ruta B · IA (30 años) |
|---|---|---|
| 300 kcal | Yoga **180 min** (4 sesiones) · Caminar tranquilo **140 min** (4) · Caminar moderado **105 min** (3) | De pie en reposo, haciendo fila **816 min** · Escribir en computadora **816 min** · Videojuego sentado **816 min** |
| 650 kcal | Bailar **135 min** (3) · Bicicleta recreativa **105 min** (3) · Trotar **90 min** (1) | Las mismas tres: **1 769 min** cada una |
| 1200 kcal | Bicicleta recreativa **180 min** (4) · Trotar **180 min** (4) · *(no hay tercera: el resto pasa de 180 min)* | Las mismas tres: **3 265 min** cada una |

La Ruta B ordena el catálogo de menor a mayor MET, así que sus primeras opciones son actividades de MET 1.3 (casi reposo). Con 65 años muestra «Acostado sin hacer nada» y «Acostado viendo televisión» (1 058 min para 300 kcal).

### 2.2 La misma actividad en las dos rutas (minutos)

Equivalencias por nombre y MET, porque **los códigos no coinciden**: el backend usa códigos del compendio anterior y el de 2024 los cambió. Por ejemplo, el código `17200` es «Caminar a paso moderado» con MET 3.5 en el backend, y en el compendio 2024 es «Caminar a paso rápido» con MET 4.8.

| Actividad (MET backend / MET IA) | 300 kcal · A / B (30 a) | 650 kcal · A / B (30 a) | 1200 kcal · A / B (30 a) | 300 kcal · B (65 a) |
|---|---|---|---|---|
| Caminar tranquilo (2.8 / 2.8) | 140 / 136 | excluida / 295 | excluida / 544 | 176 |
| Yoga (2.5 / 2.3) | 180 / 188 | excluida / 408 | excluida / 754 | 244 |
| Caminar moderado (3.5 / 3.8) | 105 / 87 | excluida / 190 | excluida / 350 | 113 |
| Bailar (5.0 / 5.0) | 65 / 61 | 135 / 133 | excluida / 245 | 79 |
| Bicicleta (6.8 / 6.8, estática en la IA) | 45 / 42 | 105 / 91 | 180 / 169 | 55 |
| Trotar (7.0 / —) | 45 / — | 90 / — | 180 / — | — |

«Excluida»: el backend no la recomienda porque pasaría de 180 min (RN-03). En la Ruta A, la edad no cambia nada: con 65 años da exactamente los mismos minutos que con 30.

### 2.3 Lectura

1. **Con el mismo MET y menos de 60 años, las fórmulas coinciden.** Las diferencias de 2 a 14 min vienen de que el backend redondea a múltiplos de 5 y reparte en sesiones (por ejemplo, 91 min → 3 sesiones de 35 = 105).
2. **Con 60 años o más difieren alrededor de un 30 %** (3.5 / 2.7 = 1.30). El backend subestima el tiempo para las personas mayores, porque usa el factor de un adulto joven.
3. **Los catálogos no son comparables.** Son 6 actividades curadas contra 95–99 del compendio, con códigos y MET distintos para «la misma» actividad. Al compendio 2024 de la IA le faltan trotar y la bicicleta al aire libre.
4. **La Ruta B, tal como está, no sirve como recomendación.** Sus primeras opciones son reposo (816 min o más) y no aplica los límites de RN-01 a RN-03.

## 3. Opciones

| | Opción | A favor | En contra |
|---|---|---|---|
| **a** | **El backend es la fuente única**; `/actividad/*` deja de llamar a la IA | Funciona sin red; ya aplica RN-01 a RN-03; la recomendación queda guardada y auditable (`formula_version`) | Pierde el factor por edad y el catálogo 2024, salvo que se traigan al dominio |
| **b** | **La IA es la fuente**; el backend la consume con *fallback* local | Un solo catálogo amplio y el factor por edad | Igual hay que mantener la fórmula del backend para el *fallback*, así que siguen siendo dos motores; la recomendación depende de la red; hay que llevar RN-01 a RN-03 a la IA |
| **c** | **Reparto explícito**: recomendación = backend; catálogo extendido por edad = IA | No hay que mover código | No resuelve H12: la misma comida sigue dando minutos distintos según la pantalla |

## 4. Decisión propuesta

**Opción (a) ampliada: el dominio del backend (`panda/dominio/recomendacion.py`) es la única fórmula de actividad de Panda, y adopta lo que la IA hacía mejor.**

1. **Factor por edad en el dominio.** `kcal_por_minuto(met, peso_kg, edad)` usa K = 3.5 para menores de 60 y K = 2.7 para 60 o más. Esto sube `FORMULA_VERSION` a `met-neto-v2`; las recomendaciones ya guardadas conservan `met-neto-v1`, así que el historial no cambia.
2. **Catálogo del backend con MET del compendio 2024.** Se actualizan los MET y códigos de `backend/data/actividades_met.csv`, que sigue siendo curado y editable en el admin. Se agrega una columna `met_60` para las personas de 60 años o más cuando el compendio de adultos mayores dé otro valor.
3. **`GET /actividad/catalogo` y `POST /actividad/calcular` se resuelven en el backend con el mismo dominio**, sin llamar al servicio de IA. El catálogo se ordena por idoneidad (como `recomendar()`) y excluye las actividades de MET menor a 2, para que nunca aparezca «De pie en reposo» como primera opción.
4. **El módulo `/v1/actividad/*` del servicio de IA se queda solo para `/demo`** y se marca como obsoleto en su OpenAPI. Se elimina en la siguiente versión mayor del servicio.

### Por qué

- La recomendación es la pantalla que más ve la persona, y **debe funcionar con la IA caída** (RNF-CF-02).
- Las reglas de seguridad (RN-01 a RN-03) ya están probadas en el dominio del backend. Llevarlas a la IA sería duplicarlas.
- El único aporte que de verdad le falta al backend es el **factor por edad**, y es una línea en una función pura.

## 5. Consecuencias

- **Positivas:** una sola cifra por comida en toda la app; sin llamadas de red para la actividad; la diferencia del 30 % para personas de 60 años o más desaparece.
- **Negativas:** el catálogo del backend sigue siendo corto (6 actividades). Ampliarlo es trabajo de curaduría, no de código.
- **Riesgo:** cambiar los MET cambia los minutos de las comidas nuevas. Por eso se sube `formula_version`, y no se recalcula el historial.

## 6. Tareas de implementación (las crea Iván al aprobar, T-276)

| # | Tarea | Dónde |
|---|---|---|
| 1 | `kcal_por_minuto` con edad (K 3.5 / 2.7) y `FORMULA_VERSION = "met-neto-v2"`, con pruebas para 30 y 65 años | `backend/panda/dominio/recomendacion.py`, `recomendacion/services.py` |
| 2 | Actualizar MET y códigos al compendio 2024 y agregar la columna `met_60` | `backend/data/actividades_met.csv`, `cargar_catalogos` |
| 3 | `/actividad/catalogo` y `/actividad/calcular` con el dominio local (sin `ClienteIA`) y sin MET < 2 | `backend/panda/estimacion/views.py` |
| 4 | Marcar `/v1/actividad/*` como obsoleto (solo `/demo`) | `ia-service/app/actividad/router.py` |
| 5 | Actualizar las pruebas de contrato que llaman a la actividad de la IA | `backend/tests/integracion/test_contrato_ia.py` |
| 6 | Registrar la decisión en el historial del *Architecture Document* | T-276 |

## 7. Cómo se reprodujo la medición

Con el repositorio en `develop`, el entorno del backend y el del servicio de IA:

```python
import csv, sys
sys.path[:0] = ["backend", "ia-service"]
from panda.dominio.recomendacion import (ActividadCatalogo, Intensidad, NivelActividad,
                                         ParametrosRecomendacion, recomendar)
from app.actividad import calculo
from app.actividad.compendio import cargar

catalogo = [ActividadCatalogo(i + 1, r["nombre"], float(r["met"]), Intensidad(r["intensidad"]))
            for i, r in enumerate(csv.DictReader(open("backend/data/actividades_met.csv")))]
compendio = cargar("ia-service/data").para_edad(30)
orden = sorted((a for a in compendio.actividades.values() if a.met > 1), key=lambda a: (a.met, a.actividad))
for kcal in (300, 650, 1200):
    reco = recomendar(kcal, 70.0, NivelActividad.MODERADO, catalogo, set(), ParametrosRecomendacion())
    print(kcal, [(a.actividad.nombre, a.duracion_min, a.sesiones) for a in reco.actividades][:3],
          [(a.actividad, calculo.minutos(kcal, a.met, 70, 30)) for a in orden[:3]])
```

## Historial de cambios

| Versión | Fecha | Autor | Cambios |
|---|---|---|---|
| 0.1 | 2026-12-07 | Estefanía López Rivas | Primera versión: comparación medida de las dos rutas (30 y 65 años; 300, 650 y 1200 kcal) y decisión propuesta |
