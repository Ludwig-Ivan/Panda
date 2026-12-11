# Panda · Endpoints del backend

Inventario sacado del código del backend (`backend/config/urls.py` y los `urls.py`/`views.py` de cada app en
`backend/panda/`). La especificación completa está en `backend/openapi.yaml`, que se regenera con
`python manage.py spectacular --file openapi.yaml --validate`.

## Datos generales

| Dato | Valor |
|---|---|
| URL base (desarrollo) | `http://localhost:8000/api/v1` |
| URL base (producción, provisional) | `https://api.panda.app/api/v1` |
| Formato | JSON en **camelCase** (`pesoKg`, `consumidaAt`) |
| Rutas | **Sin diagonal final**: `/auth/login`, no `/auth/login/` (`APPEND_SLASH=False`) |
| Autenticación | `Authorization: Bearer <accessToken>` (JWT, dura 15 min) |
| Renovación del token | El *refresh token* viaja en la cookie **`panda_rt`** (HttpOnly). `POST /auth/refresh` la lee y devuelve un `accessToken` nuevo. En el frontend se envía con `credentials: "include"` |
| Errores | `{"error": {"code": "...", "message": "...", "details": [...], "requestId": "..."}}`. `message` se puede mostrar al usuario tal cual |
| Límite por defecto | 60 peticiones/min por usuario; las rutas con otro límite lo indican en el resumen |

## Resumen

**Auth**: `No` = pública · `Cookie` = solo la cookie `panda_rt` · `Sí` = `accessToken` · `Perfil` = `accessToken`
y además perfil completo y consentimientos vigentes (si faltan: **409 `PROFILE_INCOMPLETE`** o **409
`CONSENT_REQUIRED`**).

| # | Método | Ruta | Auth | Límite | Para qué |
|---|---|---|---|---|---|
| 1 | POST | `/auth/registro` | No | 10 cada 15 min | Crear cuenta |
| 2 | POST | `/auth/login` | No | 10 cada 15 min | Iniciar sesión |
| 3 | POST | `/auth/refresh` | Cookie | 60/min | Renovar el `accessToken` |
| 4 | POST | `/auth/logout` | Sí | 60/min | Cerrar sesión |
| 5 | GET | `/usuarios/me` | Sí | 60/min | Datos de la cuenta |
| 6 | PATCH | `/usuarios/me` | Sí | 60/min | Cambiar «guardar mis fotos» |
| 7 | DELETE | `/usuarios/me` | Sí | 60/min | Eliminar la cuenta y todos sus datos |
| 8 | GET | `/usuarios/me/exportacion` | Sí | 60/min | Descargar todos mis datos en JSON |
| 9 | GET | `/consentimientos` | Sí | 60/min | Ver avisos aceptados y pendientes |
| 10 | POST | `/consentimientos` | Sí | 60/min | Aceptar avisos |
| 11 | GET | `/perfil` | Sí | 60/min | Ver perfil físico |
| 12 | PUT | `/perfil` | Sí | 60/min | Guardar perfil físico |
| 13 | GET | `/perfil/preferencias-actividad` | Sí | 60/min | Ver actividades favoritas |
| 14 | PUT | `/perfil/preferencias-actividad` | Sí | 60/min | Guardar actividades favoritas |
| 15 | GET | `/alimentos?q=` | Sí | 60/min | Buscar en el catálogo de alimentos |
| 16 | GET | `/actividades` | Sí | 60/min | Catálogo de actividades del backend |
| 17 | POST | `/estimaciones` | Perfil | 5/min y 30 al día | Registrar una comida con una foto (visión) |
| 18 | POST | `/comidas/texto` | Perfil | 5/min | Registrar una comida describiéndola con texto (IA) |
| 19 | GET | `/comidas` | Sí | 60/min | Historial de comidas (paginado) |
| 20 | POST | `/comidas` | Perfil | 60/min | Registrar una comida a mano |
| 21 | DELETE | `/comidas` | Sí | 60/min | Borrar todo el historial |
| 22 | GET | `/comidas/{id}` | Sí | 60/min | Detalle de una comida, con su recomendación |
| 23 | PATCH | `/comidas/{id}` | Sí | 60/min | Confirmar la comida o cambiar la hora |
| 24 | DELETE | `/comidas/{id}` | Sí | 60/min | Borrar una comida |
| 25 | GET | `/comidas/{id}/foto` | Sí | 60/min | Ver la foto (URL firmada) |
| 26 | DELETE | `/comidas/{id}/foto` | Sí | 60/min | Borrar solo la foto |
| 27 | POST | `/comidas/{id}/items` | Perfil | 60/min | Añadir un alimento |
| 28 | PATCH | `/comidas/{id}/items/{itemId}` | Perfil | 60/min | Corregir un alimento |
| 29 | DELETE | `/comidas/{id}/items/{itemId}` | Perfil | 60/min | Quitar un alimento |
| 30 | GET | `/comidas/{id}/correcciones` | Sí | 60/min | Historial de correcciones de una comida |
| 31 | GET | `/actividad/catalogo` | Sí | 60/min | Actividades del Compendio 2024 según la edad (IA) |
| 32 | POST | `/actividad/calcular` | Sí | 60/min | Minutos para gastar unas kcal (IA) |
| 33 | POST | `/asistente` | Sí | 20/min | Asistente de alimentación (IA) |

Fuera de `/api/v1`:

- `GET /health`: estado del servidor, sin autenticación.
- Administración de Django en `ADMIN_URL` (por defecto `/admin-dev/`), con OTP si `ADMIN_REQUIERE_OTP` está activo.
- Solo con `DEBUG` o en *staging*: `/api/schema` (OpenAPI), `/api/docs` (Swagger) y `/api/redoc`.

## Detalle

### Cuenta y sesión

#### 1. `POST /auth/registro` → 201

```json
{
  "email": "ana@correo.com",
  "password": "Panda2026segura",
  "mayorEdad": true,
  "consentimientos": [
    { "tipo": "privacidad", "version": "1.0" },
    { "tipo": "avisos_salud", "version": "1.0" },
    { "tipo": "procesamiento_terceros", "version": "1.0" }
  ]
}
```

Respuesta (**Sesion**), y deja la cookie `panda_rt`:

```json
{
  "accessToken": "eyJ...",
  "tokenType": "Bearer",
  "expiresIn": 900,
  "usuario": { "id": "…", "email": "ana@correo.com", "guardarFotos": true, "perfilCompleto": false, "consentimientosVigentes": true }
}
```

Errores propios: **409 `EMAIL_TAKEN`**, **422 `AGE_REQUIREMENT`** (sin `mayorEdad`) y **422 `CONSENT_REQUIRED`**
(faltan consentimientos vigentes).

#### 2. `POST /auth/login` → 200

Cuerpo: `{ "email": "...", "password": "..." }`. Respuesta: **Sesion**, igual que el registro. Si los datos no
coinciden: **401 `INVALID_CREDENTIALS`**.

#### 3. `POST /auth/refresh` → 200

Sin cuerpo; usa la cookie `panda_rt`. Respuesta: `{ "accessToken": "...", "tokenType": "Bearer", "expiresIn": 900 }`. Rota la cookie.

#### 4. `POST /auth/logout` → 204

Sin cuerpo. Invalida el *refresh token* y borra la cookie.

#### 5 y 6. `GET /usuarios/me` · `PATCH /usuarios/me` → 200

Respuesta (**Usuario**): `id`, `email`, `guardarFotos`, `perfilCompleto`, `consentimientosVigentes`.
`PATCH` solo acepta `{ "guardarFotos": false }`.

#### 7. `DELETE /usuarios/me` → 204

Cuerpo: `{ "password": "..." }`. Borra la cuenta con todas sus comidas, invalida sus sesiones, borra la cookie y
elimina las fotos del almacenamiento después de confirmar la transacción. Si la contraseña no es correcta:
**403 `INVALID_CREDENTIALS`**.

#### 8. `GET /usuarios/me/exportacion` → 200

Descarga un JSON (`Content-Disposition: attachment; filename="panda-mis-datos.json"`) con `exportadoAt`,
`usuario`, `perfil`, `consentimientos`, `preferenciasActividad` y `comidas` (cada una con el mismo formato que
`GET /comidas/{id}`).

#### 9 y 10. `GET` / `POST /consentimientos` → 200

`POST` recibe `{ "consentimientos": [ { "tipo": "privacidad", "version": "1.0" } ] }`.
Tipos: `privacidad`, `avisos_salud`, `procesamiento_terceros`.

Respuesta (**EstadoConsentimientos**):

```json
{
  "vigentes":   [ { "tipo": "privacidad", "version": "1.0" } ],
  "aceptados":  [ { "tipo": "privacidad", "version": "1.0", "aceptadoAt": "2026-12-06T19:00:00Z" } ],
  "pendientes": [ "avisos_salud" ]
}
```

### Perfil

#### 11 y 12. `GET /perfil` · `PUT /perfil` → 200

```json
{ "edad": 30, "sexo": "femenino", "pesoKg": 62, "estaturaCm": 165, "nivelActividad": "ligero" }
```

| Campo | Valores |
|---|---|
| `edad` | 18–100 |
| `sexo` | `femenino`, `masculino`, `no_indica` |
| `pesoKg` | 30–300 |
| `estaturaCm` | 120–230 |
| `nivelActividad` | `sedentario`, `ligero`, `moderado`, `alto` |

La respuesta agrega `updatedAt`. `GET` devuelve **404 `NOT_FOUND`** si aún no se ha capturado el perfil.

#### 13 y 14. `GET` / `PUT /perfil/preferencias-actividad` → 200

```json
{ "actividadIds": [1, 3, 6] }
```

Los ids son los de `GET /actividades`.

### Catálogos

#### 15. `GET /alimentos?q=tortilla&limit=10` → 200

`q` es obligatorio. Respuesta: `{ "data": [ { "id": 12, "nombre": "Tortilla de maíz", "kcal100g": 218, "porcionTipicaG": 30 } ] }`

#### 16. `GET /actividades` → 200

Respuesta: `{ "data": [ { "id": 1, "nombre": "Caminar a paso moderado", "met": 3.8, "intensidad": "moderada" } ] }`
Intensidad: `ligera`, `moderada`, `vigorosa`.

### Comidas

#### Formato **Comida**

Todas las rutas que crean o modifican una comida responden con este objeto (los valores son ilustrativos):

```json
{
  "id": "…",
  "estado": "borrador",
  "origen": "foto",
  "consumidaAt": "2026-12-06T14:30:00-06:00",
  "fotoUrl": "/api/v1/comidas/…/foto",
  "fotoGuardada": true,
  "kcal": { "total": 640, "min": 560, "max": 720 },
  "items": [
    { "id": "…", "alimentoId": 12, "nombre": "Tortilla de maíz", "porcionG": 30, "kcal": 65, "kcalMin": 58,
      "kcalMax": 72, "confianza": 0.82, "origen": "ia", "fuenteKcal": "catalogo", "requiereRevision": false }
  ],
  "recomendacion": {
    "kcalObjetivo": 640, "pesoKgUsado": 62, "formulaVersion": "…",
    "actividades": [
      { "actividadId": 1, "nombre": "Caminar a paso moderado", "met": 3.8, "intensidad": "moderada",
        "duracionMin": 45, "sesiones": 1, "kcalEstimadas": 210, "esPreferida": true }
    ],
    "mensaje": "…"
  },
  "avisos": [ "Las calorías son una estimación aproximada." ],
  "createdAt": "…",
  "updatedAt": "…"
}
```

Valores de los campos: `estado` = `borrador` | `confirmada` · `origen` (comida) = `foto` | `manual` | `texto` ·
`origen` (item) = `ia` | `usuario` · `fuenteKcal` = `catalogo` | `estimado_ia` | `usuario`.

La **recomendación de actividad** no tiene ruta propia: viaja en el campo `recomendacion` (puede ser `null`) y se
recalcula cada vez que cambian los alimentos o se confirma la comida. La lógica está en `panda/dominio/recomendacion.py`
y `panda/recomendacion/services.py`.

Si la comida no existe o es de otra persona, todas las rutas con `{id}` devuelven **404 `NOT_FOUND`**.

#### 17. `POST /estimaciones` → 201

`multipart/form-data` con `foto` (archivo) y `consumidaAt` opcional (no puede estar en el futuro). La IA de visión
estima los alimentos y la comida queda en **borrador** para revisarla. La foto se guarda solo si el usuario tiene
`guardarFotos = true`. Responde **Comida** y la cabecera `Location`.

Acepta la cabecera `Idempotency-Key` (UUID): si se repite en 24 h, devuelve la misma respuesta sin crear otra comida.

Errores propios: **413 `PAYLOAD_TOO_LARGE`** (más de 10 MB), **415 `UNSUPPORTED_MEDIA_TYPE`**, **422
`IMAGE_TOO_SMALL`**, **422 `NO_FOOD_DETECTED`**, **429 `DAILY_LIMIT_REACHED`** (30 fotos en 24 h, configurable con
`LIMITE_DIARIO_ESTIMACIONES`) y **503 `VISION_UNAVAILABLE`**.

#### 18. `POST /comidas/texto` → 201

```json
{ "texto": "un plato de arroz con dos piezas de pollo y una tortilla", "consumidaAt": "2026-12-06T14:30:00-06:00" }
```

`texto` de 3 a 500 caracteres; `consumidaAt` es opcional (por defecto, ahora). La comida queda en **borrador** para que
la persona la revise y la confirme. Comparte el límite de 5/min con `/estimaciones`. Respuesta:

```json
{
  "comida": { "…": "formato Comida" },
  "alimentos": [ "…lo que entendió el servicio de IA, alimento por alimento…" ],
  "totales": { "…": "…" },
  "fuentes": [ { "ingrediente": "arroz", "coincidencia": "Arroz blanco cocido", "fuente": "BAM", "porcion": "estimada" } ],
  "noEncontrados": [ { "ingrediente": "salsa de la casa", "gramos": 30, "motivo": "sin_coincidencia" } ],
  "avisos": [ "Las calorías son una estimación aproximada." ]
}
```

Errores propios: **422 `TEXT_NOT_UNDERSTOOD`** (no se entendieron alimentos) y **422 `FOOD_NOT_FOUND`** (ninguno se
encontró en BAM ni en USDA), además de los errores del servicio de IA (ver más abajo).

#### 19. `GET /comidas?limit=20&desde=2026-12-01&hasta=2026-12-07&estado=confirmada&cursor=…` → 200

Todos los parámetros son opcionales. `limit` va de 1 a 50 (20 por defecto); `estado` es `confirmada` por defecto.
Orden: de la más reciente a la más antigua. Paginación por cursor:

```json
{
  "data": [
    { "id": "…", "estado": "confirmada", "origen": "foto", "consumidaAt": "…", "tieneFoto": true,
      "kcal": { "total": 640, "min": 560, "max": 720 },
      "resumenAlimentos": [ "Arroz blanco cocido", "Pollo asado", "Tortilla de maíz" ],
      "actividadPrincipal": { "nombre": "Caminar a paso moderado", "duracionMin": 45 } }
  ],
  "meta": { "limit": 20, "nextCursor": "…" }
}
```

`resumenAlimentos` muestra como máximo tres nombres. `nextCursor` es `null` en la última página; un cursor
inválido devuelve **400 `BAD_REQUEST`**.

#### 20. `POST /comidas` → 201

Registro manual; la comida queda **confirmada** desde el inicio. Acepta `Idempotency-Key` igual que `/estimaciones`.

```json
{
  "consumidaAt": "2026-12-06T14:30:00-06:00",
  "items": [
    { "alimentoId": 12, "porcionG": 60 },
    { "nombre": "Salsa verde casera", "kcal100g": 40, "porcionG": 30 }
  ]
}
```

Cada item es **o** un alimento del catálogo (`alimentoId`) **o** uno libre (`nombre` + `kcal100g`, de 0 a 900), y
siempre lleva `porcionG` (1–2000). Máximo 20 items y 5000 kcal por comida. Responde **Comida**.

#### 21. `DELETE /comidas` → 204

Borra **todo** el historial del usuario y sus fotos. Exige la cabecera `X-Confirm: eliminar-historial`; sin ella
devuelve **400 `CONFIRMATION_REQUIRED`**.

#### 22, 23 y 24. `GET` · `PATCH` · `DELETE /comidas/{id}`

- `GET` → 200: **Comida**.
- `PATCH` → 200: `{ "estado": "confirmada" }` y/o `{ "consumidaAt": "…" }` (al menos uno). Solo se puede pasar a
  `confirmada`; si la comida no tiene alimentos devuelve **400 `VALIDATION_ERROR`**. Al confirmar se genera la
  recomendación. Responde **Comida**.
- `DELETE` → 204: borra la comida y su foto.

#### 25 y 26. `GET` · `DELETE /comidas/{id}/foto`

- `GET` → 302 a una URL prefirmada que dura 10 minutos. Con `?redirect=false` → 200 y
  `{ "url": "…", "expiraEn": 600 }`.
- `DELETE` → 204: borra solo la foto; la comida se conserva.
- Si la comida no tiene foto: **404 `NOT_FOUND`**.

#### 27, 28 y 29. Correcciones de alimentos

- `POST /comidas/{id}/items` → 200: añade un item (mismo formato que en `POST /comidas`). Máximo 20 por comida.
- `PATCH /comidas/{id}/items/{itemId}` → 200: cambia `porcionG`, o cambia el alimento por otro del catálogo
  (`alimentoId`) o por uno libre (`nombre` + `kcal100g`). Al menos un campo.
- `DELETE /comidas/{id}/items/{itemId}` → 200: quita el item. En una comida **confirmada** no se puede quitar el
  último: **409 `LAST_ITEM`**.

Las tres responden la **Comida** completa con el total y la recomendación recalculados, y dejan un registro en
`/correcciones`.

#### 30. `GET /comidas/{id}/correcciones` → 200

```json
{ "data": [ { "id": 1, "itemId": "…", "tipo": "editar", "valorAnterior": { "…": "…" }, "valorNuevo": { "…": "…" }, "createdAt": "…" } ] }
```

`tipo`: `agregar`, `editar`, `eliminar`.

### Rutas que usan el servicio de IA

`POST /comidas/texto` (18) y las tres de abajo llaman al servicio `ia-service`. Si no responde tras un reintento
devuelven **503 `AI_UNAVAILABLE`**; si responde con datos inválidos, **502 `AI_BAD_RESPONSE`**. En ambos casos el
frontend debe ofrecer reintentar o capturar a mano. Las rutas de actividad necesitan el perfil capturado; sin él
devuelven **409 `PROFILE_INCOMPLETE`**.

#### 31. `GET /actividad/catalogo?categoria=Caminar` → 200

Actividades del Compendio 2024 que corresponde a la **edad del perfil** (adultos o 60+). `categoria` es opcional
(hasta 40 caracteres).

#### 32. `POST /actividad/calcular` → 200

```json
{ "kcal": 500, "codigo": "1719060", "neto": true }
```

Usa el peso y la edad del perfil. Devuelve los minutos necesarios y el detalle del cálculo (MET, kcal por minuto y
fórmula). `neto` es opcional (por defecto `true`).

#### 33. `POST /asistente` → 200

```json
{
  "mensaje": "¿Qué puedo cenar ligero?",
  "historial": [ { "rol": "usuario", "texto": "Hola" }, { "rol": "asistente", "texto": "¡Hola! ¿En qué te ayudo?" } ]
}
```

`mensaje` hasta 1,000 caracteres; `historial` hasta 10 turnos. El backend agrega como contexto el perfil del usuario y
sus comidas de las últimas 24 horas (sin fotos ni ids). Respuesta: `{ "respuesta": "...", "enTema": true }`.
`enTema` es `false` cuando la pregunta no era de alimentación ni de la app. Las conversaciones no se guardan.

## Pendientes

| Qué | Estado |
|---|---|
| Recuperar contraseña | El frontend tiene la pantalla `/recuperar` y enlaces desde Iniciar sesión y Crear cuenta, pero el backend no tiene ninguna ruta para eso (por ejemplo, `POST /auth/recuperar`). |
| App `panda/recomendacion` | No tiene `urls.py` y no está montada en `config/urls.py`. A propósito: la recomendación viaja dentro de la comida. Solo haría falta una ruta propia si el frontend la necesita aparte. |

Rutas que el backend ya tiene y el frontend todavía no usa: `GET /actividad/catalogo`, `POST /actividad/calcular`,
`GET /comidas/{id}/correcciones` y `GET /usuarios/me/exportacion`.
