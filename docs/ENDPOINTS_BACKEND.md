# Panda · Endpoints del backend

Generado del código del backend (rama `feature/SCRUM-739-cliente-ia-backend`, que incluye las rutas que usan el
servicio de IA) con `python manage.py spectacular --validate`. La especificación completa está en
`openapi-backend.yaml`.

## Datos generales

| Dato | Valor |
|---|---|
| URL base (desarrollo) | `http://localhost:8000/api/v1` |
| URL base (producción, provisional) | `https://api.panda.app/api/v1` |
| Formato | JSON en **camelCase** (`pesoKg`, `consumidaAt`) |
| Rutas | **Sin diagonal final**: `/auth/login`, no `/auth/login/` |
| Autenticación | `Authorization: Bearer <accessToken>` (JWT, dura 15 min) |
| Renovación del token | El *refresh token* viaja en la cookie **`panda_rt`** (HttpOnly). `POST /auth/refresh` la lee y devuelve un `accessToken` nuevo. En el frontend se envía con `credentials: "include"` |
| Errores | `{"error": {"code": "...", "message": "...", "details": [...], "requestId": "..."}}`. `message` se puede mostrar al usuario tal cual |

## Resumen

| # | Método | Ruta | Auth | Límite | Para qué |
|---|---|---|---|---|---|
| 1 | POST | `/auth/registro` | No | 10 cada 15 min | Crear cuenta |
| 2 | POST | `/auth/login` | No | 10 cada 15 min | Iniciar sesión |
| 3 | POST | `/auth/refresh` | Cookie | 60/min | Renovar el `accessToken` |
| 4 | POST | `/auth/logout` | Sí | 60/min | Cerrar sesión |
| 5 | GET | `/usuarios/me` | Sí | 60/min | Datos de la cuenta |
| 6 | PATCH | `/usuarios/me` | Sí | 60/min | Cambiar «guardar mis fotos» |
| 7 | GET | `/perfil` | Sí | 60/min | Ver perfil físico |
| 8 | PUT | `/perfil` | Sí | 60/min | Guardar perfil físico |
| 9 | GET | `/perfil/preferencias-actividad` | Sí | 60/min | Ver actividades favoritas |
| 10 | PUT | `/perfil/preferencias-actividad` | Sí | 60/min | Guardar actividades favoritas |
| 11 | GET | `/consentimientos` | Sí | 60/min | Ver avisos aceptados y pendientes |
| 12 | POST | `/consentimientos` | Sí | 60/min | Aceptar avisos |
| 13 | GET | `/alimentos?q=` | Sí | 60/min | Buscar en el catálogo de alimentos |
| 14 | GET | `/actividades` | Sí | 60/min | Catálogo de actividades del backend |
| 15 | POST | `/comidas/texto` | Sí | 5/min | Registrar una comida describiéndola con texto (IA) |
| 16 | GET | `/actividad/catalogo` | Sí | 60/min | Actividades del Compendio 2024 según la edad (IA) |
| 17 | POST | `/actividad/calcular` | Sí | 60/min | Minutos para gastar unas kcal (IA) |
| 18 | POST | `/asistente` | Sí | 20/min | Asistente de alimentación (IA) |

Fuera de `/api/v1`: `GET /health` (estado del servidor, sin autenticación) y `/admin-dev/` (administración de Django).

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

#### 2. `POST /auth/login` → 200

Cuerpo: `{ "email": "...", "password": "..." }`. Respuesta: **Sesion**, igual que el registro.

#### 3. `POST /auth/refresh` → 200

Sin cuerpo; usa la cookie `panda_rt`. Respuesta: `{ "accessToken": "...", "tokenType": "Bearer", "expiresIn": 900 }`. Rota la cookie.

#### 4. `POST /auth/logout` → 204

Sin cuerpo. Invalida el *refresh token* y borra la cookie.

#### 5 y 6. `GET /usuarios/me` · `PATCH /usuarios/me` → 200

Respuesta (**Usuario**): `id`, `email`, `guardarFotos`, `perfilCompleto`, `consentimientosVigentes`.
`PATCH` solo acepta `{ "guardarFotos": false }`.

### Perfil

#### 7 y 8. `GET /perfil` · `PUT /perfil` → 200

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

La respuesta agrega `updatedAt`.

#### 9 y 10. `GET` / `PUT /perfil/preferencias-actividad` → 200

```json
{ "actividadIds": [1, 3, 6] }
```

Los ids son los de `GET /actividades`.

#### 11 y 12. `GET` / `POST /consentimientos` → 200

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

### Catálogos

#### 13. `GET /alimentos?q=tortilla&limit=10` → 200

`q` es obligatorio. Respuesta: `{ "data": [ { "id": 12, "nombre": "Tortilla de maíz", "kcal100g": 218, "porcionTipicaG": 30 } ] }`

#### 14. `GET /actividades` → 200

Respuesta: `{ "data": [ { "id": 1, "nombre": "Caminar a paso moderado", "met": 3.8, "intensidad": "moderada" } ] }`
Intensidad: `ligera`, `moderada`, `vigorosa`.

### Rutas que usan el servicio de IA

Si el servicio de IA no responde, estas rutas devuelven **503 `AI_UNAVAILABLE`**. Si responde con datos inválidos,
devuelven **502 `AI_BAD_RESPONSE`**. En ambos casos el frontend debe ofrecer reintentar o capturar a mano.

#### 15. `POST /comidas/texto` → 201

```json
{ "texto": "un plato de arroz con dos piezas de pollo y una tortilla", "consumidaAt": "2026-12-06T14:30:00-06:00" }
```

`texto` de 3 a 500 caracteres; `consumidaAt` es opcional (por defecto, ahora). La comida queda en **borrador** para que
la persona la revise y la confirme. Ejemplo de respuesta (los valores son ilustrativos):

```json
{
  "comida": {
    "id": "…", "estado": "borrador", "origen": "texto", "consumidaAt": "…",
    "kcalTotal": 640, "kcalMin": 560, "kcalMax": 720,
    "items": [
      { "id": "…", "nombre": "Arroz blanco cocido", "porcionG": 150, "kcal100g": 130, "kcal": 195,
        "kcalMin": 170, "kcalMax": 220, "confianza": 0.8, "origen": "ia", "fuenteKcal": "estimado_ia",
        "requiereRevision": true }
    ]
  },
  "fuentes": [ { "ingrediente": "arroz", "coincidencia": "Arroz blanco cocido", "fuente": "BAM", "porcion": "estimada" } ],
  "noEncontrados": [ { "ingrediente": "salsa de la casa", "gramos": 30, "motivo": "sin_coincidencia" } ],
  "avisos": [ "Las calorías son una estimación aproximada." ]
}
```

Errores propios: **422 `TEXT_NOT_UNDERSTOOD`** (no se entendieron alimentos) y **422 `FOOD_NOT_FOUND`** (ninguno se
encontró en BAM ni en USDA).

Valores de los campos: `estado` = `borrador` | `confirmada` · `origen` = `foto` | `manual` | `texto` ·
`fuenteKcal` = `catalogo` | `estimado_ia` | `usuario`.

#### 16. `GET /actividad/catalogo?categoria=Caminar` → 200

Actividades del Compendio 2024 que corresponde a la **edad del perfil** (adultos o 60+). `categoria` es opcional.

#### 17. `POST /actividad/calcular` → 200

```json
{ "kcal": 500, "codigo": "1719060", "neto": true }
```

Usa el peso y la edad del perfil. Devuelve los minutos necesarios y el detalle del cálculo (MET, kcal por minuto y
fórmula). `neto` es opcional (por defecto `true`).

#### 18. `POST /asistente` → 200

```json
{
  "mensaje": "¿Qué puedo cenar ligero?",
  "historial": [ { "rol": "usuario", "texto": "Hola" }, { "rol": "asistente", "texto": "¡Hola! ¿En qué te ayudo?" } ]
}
```

`mensaje` hasta 1,000 caracteres; `historial` hasta 10 turnos. Respuesta: `{ "respuesta": "...", "enTema": true }`.
`enTema` es `false` cuando la pregunta no era de alimentación ni de la app. Las conversaciones no se guardan.

## Lo que el frontend usa y el backend todavía no tiene (PF-02)

El cliente real del frontend llama a estas rutas, que el backend aún no expone o que tienen otra forma. Hay que
acordar el contrato antes de conectar los dos.

| El frontend llama a | En el backend |
|---|---|
| Todas las rutas con diagonal final (`/auth/login/`) | Sin diagonal final (`/auth/login`) |
| `POST /comidas/analizar/` (foto) | No existe todavía; el adaptador de visión está listo (`VISION_PROVIDER=ia_propia`) |
| `GET /comidas/`, `GET /comidas/hoy/`, `GET/DELETE /comidas/:id/` | No existen todavía (el modelo de datos sí) |
| `GET /comidas/:id/recomendacion/` | No existe; la lógica está en `panda/dominio/recomendacion.py` |
| `POST /asistente/ayuda/` | `POST /asistente` |
| `POST /auth/recuperar/` | No existe |
| `GET /catalogos/alimentos/` | `GET /alimentos?q=` |
| Borrar historial y borrar cuenta | No existen |
