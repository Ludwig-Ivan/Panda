# Panda · Documento de contexto del proyecto

> **Qué es este documento.** Una explicación extensa de qué es Panda, cómo está construido hoy, en qué estado real se encuentra cada pieza y cómo debería terminar funcionando. Está pensado para que una persona nueva (o un agente de IA) pueda entender el sistema completo sin tener que reconstruirlo leyendo todo el repositorio.
>
> **Base documental.** Se construyó a partir del grafo de conocimiento del repositorio (`graphify-out/graph.json` y `graphify-out/GRAPH_REPORT.md`), contrastado con lectura directa del código, la configuración, los documentos de visión, los ADR y los PRs. Cuando el grafo y el código no coinciden, manda el código y se señala la discrepancia.

| Campo | Valor |
|---|---|
| Proyecto | Panda — agente inteligente para estimar calorías por foto/texto y recomendar actividad física |
| Tipo | Proyecto académico de Ingeniería en Sistemas Computacionales (Tecnológico de Jiquilpan, Michoacán) |
| Equipo | Ludwig Iván Ortiz Sierra (Scrum Master), Estefanía López Rivas (Product Owner), Sergio Octavio Cervantes Múgica (Development Team) · Docente: Leoardo Martínez Gonzales |
| Fecha de este documento | 2026-12-09 |
| Commit del grafo | `3619320e` (rama `feat/catalogos-fdc-y-met-compendio`) |
| HEAD al escribir | `9292321` (rama `fix/ia-asistente-llm`); ambas ramas divergen en 2 commits por lado desde su ancestro común. El grafo describe la rama de catálogos, no exactamente este `HEAD` |
| Corpus del grafo | 327 archivos, ~97 327 palabras, 2 514 nodos, 5 235 aristas, 154 comunidades |
| Documentos hermanos | `README.md`, `docs/VISION_DE_PROYECTO.pdf`, `docs/ENDPOINTS_BACKEND.md`, `docs/GUIA_LEVANTAMIENTO.md`, `ia-service/README.md`, `ia-service/docs/contrato-vision.md`, `ia-service/modelo/FICHA_MODELO.md`, `docs/adr/ADR-01-fuente-actividad.md`, `ia-service/docs/adr/ADR-IA-01-host-del-servicio.md` |

**Leyenda de estado usada en todo el documento**

| Marca | Significado |
|---|---|
| ✅ | Implementado en código y coherente con lo documentado |
| 🟡 | Implementado, pero parcial, sin aprobación formal o con deuda conocida |
| ⛔ | No implementado o solo documentado |
| 📄 | Documento existente pero desactualizado respecto al código |
| ⚠️ | Riesgo o discrepancia que conviene resolver |

---

## Índice

1. [Resumen ejecutivo](#1-resumen-ejecutivo)
2. [Visión, alcance y requisitos](#2-visión-alcance-y-requisitos)
3. [Arquitectura actual](#3-arquitectura-actual)
4. [Backend Django, elemento por elemento](#4-backend-django-elemento-por-elemento)
5. [Servicio de IA, elemento por elemento](#5-servicio-de-ia-elemento-por-elemento)
6. [Frontend, elemento por elemento](#6-frontend-elemento-por-elemento)
7. [Datos y almacenamiento](#7-datos-y-almacenamiento)
8. [Seguridad, privacidad y cumplimiento](#8-seguridad-privacidad-y-cumplimiento)
9. [Infraestructura, CI/CD y operación](#9-infraestructura-cicd-y-operación)
10. [Estado actual real](#10-estado-actual-real)
11. [Brechas y pendientes priorizados](#11-brechas-y-pendientes-priorizados)
12. [Estado objetivo: cómo debería terminar funcionando](#12-estado-objetivo-cómo-debería-terminar-funcionando)
13. [Decisiones abiertas (ADR pendientes)](#13-decisiones-abiertas-adr-pendientes)
14. [Cómo mantener este documento](#14-cómo-mantener-este-documento)
15. [Apéndices](#15-apéndices)

---

## 1. Resumen ejecutivo

### 1.1 Qué es Panda

Panda es una aplicación web que reduce el registro manual de comidas a **una fotografía o una frase**. El flujo ideal es:

1. La persona toma o sube una foto de su plato.
2. Un modelo de visión estima las calorías y los macronutrientes del platillo, siempre como **rango** y no como cifra exacta.
3. La persona revisa y corrige porciones o alimentos.
4. El sistema calcula cuántos minutos de distintas actividades físicas equivalen a esa comida, según su peso, edad y nivel de actividad.
5. Todo queda en un historial consultable; un asistente conversacional responde dudas sobre alimentación y actividad.
6. La persona puede exportar sus datos, dejar de guardar fotos, borrar comidas o eliminar su cuenta.

Panda **no diagnostica ni sustituye** a un nutriólogo, médico o entrenador. Es una herramienta informativa.

### 1.2 Estado en una frase

**El MVP está funcionalmente construido de punta a punta en backend, servicio de IA y frontend, con integración real foto → estimación → revisión → recomendación → historial; lo que falta es cerrar decisiones formales (contrato de visión, ADR de actividad, publicación del modelo), endurecer la experiencia de usuario en algunos puntos y ejecutar el despliegue a Staging/Producción.** El README y el documento de endpoints van por detrás del código.

### 1.3 Las cinco ideas que explican el diseño

1. **El backend es el dueño de la verdad.** El servicio de IA no guarda nada: ni fotos, ni resultados, ni datos de usuario. El backend persiste la estimación original, las correcciones, la recomendación y la auditoría.
2. **La estimación es un rango, no un número.** El dominio `panda/dominio/calorias.py` calcula kcal, mínimo y máximo según la fuente (catálogo, IA o usuario) y la confianza; marca `requiere_revision` cuando corresponde.
3. **La foto es opcional y efímera.** Se valida por contenido, se re-codifica a WebP sin EXIF y solo se guarda si la persona lo autorizó (`guardar_fotos`). La base de datos nunca almacena la imagen.
4. **La IA está detrás de un puerto.** `VisionProvider` permite cambiar el modelo sin tocar el resto del sistema; un adaptador traduce la respuesta real y un envoltorio añade reintento, presupuesto de tiempo y cortacircuitos.
5. **El dominio esframework-free y auditable.** `panda/dominio` no importa Django (lo impone `import-linter`), se prueba aparte y versiona sus fórmulas (`met-neto-v2`), de modo que el historial se puede reproducir.

---

## 2. Visión, alcance y requisitos

Esta sección resume el documento `docs/VISION_DE_PROYECTO.pdf` (14 páginas, octubre de 2026), que es la referencia del **estado objetivo** del producto.

### 2.1 Problema y propuesta

Registrar alimentos a mano es tardado: hay que buscar cada producto, estimar cantidades y capturar datos. Además, un número de calorías no dice nada práctico a quien no es especialista. Panda propone una interacción más natural —una foto— y traduce el resultado en algo comprensible: **alternativas de actividad física con duración estimada**.

### 2.2 Objetivo general

Desarrollar un agente de IA capaz de analizar fotografías de alimentos, identificar los alimentos presentes, estimar su contenido calórico y presentar alternativas de actividad física relacionadas con el gasto energético, mediante una interfaz sencilla y servicios independientes.

### 2.3 Objetivos específicos (resumen)

Registro e inicio de sesión; captura o carga de fotos; procesamiento por un servicio de IA; identificación de alimentos; estimación de porciones cuando sea posible; consulta de valores calóricos; visualización por alimento y total; generación de alternativas de ejercicio; historial; consulta de resultados anteriores; arquitectura preparada para separar usuarios, análisis, nutrición y recomendaciones; pruebas de las funcionalidades principales.

### 2.4 Alcance y fuera de alcance

**Dentro de la primera versión:** autenticación básica, carga de imágenes, análisis de alimentos, estimación calórica, presentación del total, generación de opciones de actividad e historial. Los resultados deben mostrarse claramente como aproximados.

**Fuera de alcance:** diagnósticos médicos o nutricionales; sustituir a un profesional; garantizar porciones exactas solo con una foto; prescribir rutinas clínicas o tratamientos; integración con wearables en la primera versión.

### 2.5 Usuarios y necesidades

| ID | Necesidad | Usuario | Prioridad |
|---|---|---|---|
| N-01 | Registrarse, iniciar sesión y mantener un perfil con datos físicos | Todos | Alta |
| N-02 | Subir o tomar una foto de la comida | Todos | Alta |
| N-03 | Obtener la estimación con desglose por alimento | Todos | Alta |
| N-04 | Corregir manualmente alimentos o porciones detectados por la IA | Todos | Alta |
| N-05 | Recibir una recomendación de ejercicios equivalente a las calorías | Todos | Alta |
| N-06 | Consultar el historial de comidas y ejercicios | Todos | Media |
| N-07 | Ajustar rutinas según nivel de entrenamiento y equipo disponible | Deportista | Media |
| N-08 | Definir meta de peso y ver progreso en gráficas | Usuario con meta | Media |
| N-09 | Recibir avisos al superar el consumo planeado | Usuario con meta | Baja |
| N-10 | Gestionar usuarios y catálogos | Administrador | Media |
| N-11 | Monitorear el funcionamiento del servicio de IA | Administrador | Baja |

> **Lectura de estado:** N-01 a N-05 están cubiertas por el MVP actual (con la salvedad de que la foto devuelve totales del platillo, no desglose por alimento). N-06 está cubierta por historial y exportación. N-07 a N-09 (metas, gráficas, avisos) **no** están implementadas. N-10 está cubierta por el admin de Django (catálogos y usuarios). N-11 está cubierta parcialmente por `/health`, `/ready` y `/metrics` del servicio de IA.

### 2.6 Requisitos funcionales

| ID | Requisito | Estado actual |
|---|---|---|
| RF-01 | Crear cuenta, iniciar sesión y editar perfil | ✅ |
| RF-02 | Cargar imagen desde cámara o galería | ✅ (frontend + backend) |
| RF-03 | Identificar alimentos y estimar porción | 🟡 (el modelo devuelve totales; se representa como un ítem «Platillo estimado») |
| RF-04 | Mostrar calorías totales como rango y desglose por alimento | 🟡 (rango ✅; desglose real por alimento ⛔ con el modelo actual) |
| RF-05 | Corregir alimentos y porciones | ✅ (agregar, editar, eliminar; auditoría inmutable) |
| RF-06 | Generar ejercicios con duración según calorías y perfil | ✅ |
| RF-07 | Guardar historial de comidas, calorías y ejercicios | ✅ |
| RF-08 | Mostrar estadísticas de consumo y gasto por periodo | ⛔ (solo listado, sin agregados) |
| RF-09 | Admin de usuarios y catálogos | ✅ (Django admin con restricciones) |

### 2.7 Requisitos no funcionales

| ID | Categoría | Requisito |
|---|---|---|
| RNF-01 | Rendimiento | El análisis de una foto debe devolver resultado en pocos segundos en condiciones normales |
| RNF-02 | Usabilidad | Flujo principal en pocos pasos, usable desde móvil |
| RNF-03 | Privacidad | Fotos y datos de salud son información sensible: acceso solo del propietario y almacenamiento protegido |
| RNF-04 | Seguridad | Autenticación y comunicación cifrada |
| RNF-05 | Escalabilidad | El servicio de IA (el más costoso) debe poder escalar de forma independiente |
| RNF-06 | Mantenibilidad | Código organizado por servicios, documentado y versionado |

### 2.8 Criterios generales de éxito

Cargar una foto correctamente; devolver alimentos detectados o informar cuando no se puede; presentar una estimación comprensible; mostrar varias alternativas de actividad; poder almacenar y recuperar el análisis; comunicar errores con claridad; demostrar un incremento funcional al final de cada Sprint.

---

## 3. Arquitectura actual

### 3.1 Vista de componentes (monorepo)

```mermaid
flowchart TD
    subgraph Cliente
        FE["Frontend SPA<br/>React 18 + Vite 8<br/>React Router 7"]
    end

    subgraph "Backend (Django 5.2 + DRF)"
        API["API REST /api/v1"]
        ADM["Django Admin<br/>catálogos y usuarios"]
        DOM["panda/dominio<br/>fórmulas puras"]
        API --> DOM
        ADM --> DOM
    end

    subgraph "Servicio de IA (FastAPI 0.2.0)"
        VIS["/v1/vision/estimar<br/>SigLIP2 + CalorieK"]
        TXT["/v1/texto/estimar<br/>Qwen + BAM/USDA"]
        ACT["/v1/actividad/*<br/>compendios 2024"]
        ASI["/v1/asistente/responder<br/>Qwen + contexto"]
    end

    PG[("PostgreSQL 16<br/>pg_trgm · unaccent")]
    R2[("Cloudflare R2 / local / memory<br/>fotos WebP")]
    LLM["Ollama / vLLM<br/>Qwen3-4B"]

    FE -->|"HTTPS · JWT Bearer<br/>refresh en cookie HttpOnly"| API
    API --> PG
    API -->|"X-API-Key · red privada"| VIS
    API -->|"X-API-Key"| TXT
    API -->|"X-API-Key"| ACT
    API -->|"X-API-Key"| ASI
    API --> R2
    ASI --> LLM
    TXT --> LLM
```

**Regla de oro:** el frontend **nunca** habla con el servicio de IA. Todo pasa por el backend, que añade autenticación de usuario, permisos, límites, persistencia y traducción de errores.

### 3.2 Mapa del repositorio

```text
Panda/
├── backend/                 Django 5.2 + DRF (API, dominio, admin, jobs)
│   ├── config/              settings {base,dev,test,prod}, urls, wsgi/asgi
│   ├── panda/
│   │   ├── comun/           errores, middleware, idempotencia, paginación, storage, salud
│   │   ├── identidad/       usuario, perfil, consentimientos, preferencias, JWT
│   │   ├── catalogos/       alimentos y actividades (catálogos curados + FDC/compendio)
│   │   ├── comidas/         comida, items, correcciones, historial, borrado
│   │   ├── estimacion/      puerto de visión, adaptadores, cliente de IA, texto, imágenes
│   │   ├── recomendacion/   modelos y servicio de recomendación (persistencia)
│   │   └── dominio/         fórmulas puras: calorías, recomendación, normalización
│   ├── data/                actividades_met.csv, alimentos_curados.csv, alimentos_fdc.csv
│   ├── tests/               27 archivos de prueba por área
│   └── openapi.yaml         contrato generado/validado en CI
├── frontend/                React + Vite (SPA)
│   └── src/
│       ├── pages/           auth, onboarding, meal, ajustes, historial, recomendación
│       ├── components/      layouts, formularios, chat de ayuda
│       ├── context/         MealDraft (borrador de comida)
│       ├── lib/             api.js, mealsApi.js, userApi.js, mocks
│       └── data/            datos de ejemplo (modo mock, hoy sin cablear)
├── ia-service/              FastAPI (visión, texto, actividad, asistente)
│   ├── app/                 main, config, seguridad, límite, estado, observabilidad, llm
│   │   ├── vision/          modelo, preprocesamiento, imagen, pesos, filtro, rango
│   │   ├── texto/           BAM, USDA, extracción, búsqueda, servicio
│   │   ├── actividad/       compendios y cálculo
│   │   └── asistente/       contexto, filtro de tema, servicio
│   ├── modelo/              test_metrics.json + ficha del modelo
│   ├── deploy/              compose de producción y alertas Prometheus
│   └── scripts/             publicar_modelo, evaluar_texto, prueba_carga, probar
├── docs/                    visión, endpoints, guía, ADR, PRs
├── scripts/                 humo_local.py
├── docker-compose.yml       stack local completo
└── .github/workflows/       backend-ci, ia-ci, integracion-local, codeql, rama-origen
```

### 3.3 Vista de despliegue local

El `docker-compose.yml` raíz define:

| Servicio | Imagen / build | Puerto host | Perfil | Notas |
|---|---|---|---|---|
| `db` | `postgres:16` | 5432 | — | Volumen `pgdata`, healthcheck `pg_isready` |
| `api` | `backend/Dockerfile` | 8000 | — | Migra, carga catálogos, crea usuario demo y arranca `runserver` |
| `ia` | `ia-service/Dockerfile` (CPU) | 8100 | — | FastAPI + uvicorn; volumen `modelos` para `best.pt` |
| `frontend` | `frontend/Dockerfile` (Nginx) | 80 (interno) | — | Build con `VITE_API_URL=/api/v1` y proxy Nginx |
| `web` | Node + Vite dev server | 5173 | `web` | Alternativa de desarrollo; no levantar junto a `frontend` |
| `ollama` | `ollama/ollama` | 11434 | `llm` | LLM para texto y asistente |
| `ia-pruebas` | build `ia-service` | — | `test` | Ejecuta ruff + pytest del servicio |
| `integracion` | build `backend` | — | `test` | pytest `-m integracion` contra la IA real |
| `ia-gpu` | `docker-compose.gpu.yml` | 8100 | — | Variante con GPU para Ollama/transformers |

Variables centralizadas en `.env` de la raíz; `.env.example` es la única plantilla. El backend y el servicio de IA también leen `../.env` en ejecución local; `backend/.env` e `ia-service/.env` solo se mantienen por compatibilidad.

### 3.4 Flujo real de una comida por foto

```mermaid
sequenceDiagram
    autonumber
    participant U as Persona
    participant FE as Frontend (SPA)
    participant API as Backend Django
    participant DOM as Dominio
    participant IA as Servicio de IA
    participant DB as PostgreSQL
    participant ST as R2 / storage

    U->>FE: Toma o elige una foto
    FE->>API: POST /api/v1/estimaciones (multipart + Idempotency-Key)
    API->>API: Permiso: perfil completo + consentimientos vigentes
    API->>DB: ¿Menos de 30 estimaciones por foto en 24 h?
    API->>API: procesar_foto(): valida, quita EXIF, re-codifica WebP
    API->>IA: POST /v1/vision/estimar (X-API-Key, timeout 10 s)
    IA->>IA: valida imagen, (filtro opcional), inferencia SigLIP2+CalorieK
    IA-->>API: nutrientes con rango ±%MAE + modelo/versión + latencia
    API->>DOM: mapea a un ítem «Platillo (estimado por foto)» y calcula rango
    API->>DB: crea Comida en BORRADOR + items + estimación original
    API->>ST: guarda WebP si guardar_fotos = true
    API->>DOM: recalcula total y regenera recomendación (met-neto-v2)
    API->>DB: guarda Recomendacion + RecomendacionItem
    API-->>FE: 201 Comida (items, rango, recomendación embebida)
    U->>FE: Revisa y corrige items
    FE->>API: POST/PATCH/DELETE items + PATCH estado=confirmada
    API->>DB: registra Correccion y recalcula recomendación
    API-->>FE: Comida confirmada
```

**Puntos finos del flujo:**

- La llamada a la IA ocurre **fuera** de la transacción de base de datos: puede tardar segundos y no debe bloquear una conexión.
- Si el almacenamiento falla, la estimación continúa sin foto (se registra un warning); la foto nunca es requisito para el resultado.
- La recomendación se **regenera en cada cambio** de la comida; solo hay una recomendación vigente por comida (RD-05).
- La comida nace en `borrador` y caduca a las 24 h si no se confirma.

### 3.5 Flujo por texto (alternativa a la foto)

1. El frontend envía `POST /api/v1/comidas/texto` con una descripción de 3 a 500 caracteres.
2. El backend llama a `POST /v1/texto/estimar` del servicio de IA.
3. El servicio usa Qwen para extraer ingredientes y gramos; busca cada ingrediente en la **BAM** (tabla de composición mexicana) y, si no está, en **USDA FoodData Central**; devuelve kcal/macros por ingrediente, fuente y avisos.
4. El backend crea una `Comida` en borrador con `origen=texto`, `fuente_kcal=catalogo` y confianza 0.90 si la persona indicó gramos o 0.60 si los estimó el modelo.
5. El usuario revisa y confirma igual que con la foto.

### 3.6 Flujo de actividad y asistente

- **Recomendación (pantalla principal):** se calcula en el backend con `panda/dominio/recomendacion.py` y se guarda. Usa el catálogo de `catalogos.Actividad` (95 actividades del compendio 2024, con `met` y `met_60`), el peso y la edad del perfil y las preferencias de la persona. Aplica reglas de seguridad: intensidad permitida según nivel, máximo 90 min continuos, sesiones de 45 min, tope de 180 min y 5 actividades, múltiplos de 5.
- **Catálogo/cálculo de actividad (endpoints `/actividad/*`):** hoy se resuelven llamando al servicio de IA (`ClienteIA`), no al dominio local. Esto mantiene dos motores y contradice la opción (a) del ADR-01 (ver §10.3).
- **Asistente:** el backend arma un contexto con el perfil y las comidas de las últimas 24 h de **quien pregunta** (sin fotos ni IDs) y llama a `POST /v1/asistente/responder`. El servicio clasifica si la pregunta está en tema; si no, devuelve una redirección fija. No se guardan conversaciones.

---

## 4. Backend Django, elemento por elemento

### 4.1 Configuración y arranque

| Elemento | Detalle |
|---|---|
| Settings | `config.settings.base` (común), `dev` (DEBUG, cookie no segura), `test` (storage memoria, cache locmem, MD5, visión fake), `prod` (SSL, HSTS, OTP admin, Sentry) |
| Apps | `comun`, `identidad`, `catalogos`, `comidas`, `estimacion`, `recomendacion` |
| Usuario | `AUTH_USER_MODEL = identidad.Usuario` (UUID, email como identificador) |
| Contraseñas | Argon2id primero; validadores de longitud mínima 8, común, numérica y letra+número |
| DB | PostgreSQL vía `DATABASE_URL`, `CONN_MAX_AGE=60`, health checks |
| Caché | `default`: base de datos (throttling e idempotencia entre workers); `local`: locmem (catálogo de actividades) |
| API | DRF con camelCase de entrada/salida, sin barra final (`APPEND_SLASH=False`), JWT, throttling por usuario |
| OpenAPI | `drf-spectacular`; esquema en `/api/schema`, Swagger `/api/docs`, Redoc `/api/redoc` solo con DEBUG o staging |
| Parámetros de negocio | `settings.PANDA` (consentimientos, avisos, estimación, recomendación, visión, TTL de borradores) |
| Logs | `structlog` JSON, sin datos personales |
| Salud | `GET /health` con checks de DB, storage, visión y servicio de IA |

**Decisiones relevantes**

- Los parámetros de negocio **no** están hardcodeados en la lógica: viven en `settings.PANDA` y se pueden ajustar por entorno.
- El backend es síncrono (WSGI/Gunicorn). Por eso los clientes de IA usan `httpx.Client` compartido y no `AsyncClient`.
- La API no usa barra final; el frontend debe respetarlo.

### 4.2 `panda.comun` (núcleo transversal)

| Archivo | Responsabilidad |
|---|---|
| `errores.py` | Jerarquía `ErrorPanda` + manejador único. Formato `{"error": {"code", "message", "details", "requestId"}}`; `message` es apto para el usuario. Subclases: `SolicitudInvalida`, `ErrorValidacion`, `ConfirmacionRequerida`, `NoAutenticado`, `CredencialesInvalidas`, `NoEncontrado`, `EmailTomado`, `PerfilIncompleto`, `ConsentimientoRequerido`, `UltimoItem`, `ArchivoMuyGrande`, `FormatoNoSoportado`, `EdadRequerida`, `ImagenMuyPequena`, `SinComidaDetectada`, `LimiteDiarioAlcanzado`, `VisionNoDisponible`. |
| `middleware.py` | `RequestIdMiddleware`: respeta un `X-Request-Id` válido o genera uno; lo devuelve en la respuesta y lo usa en logs. |
| `idempotencia.py` | `con_idempotencia(request, ejecutar)`: usa `Idempotency-Key` + caché para no duplicar comidas si el cliente reintenta. |
| `paginacion.py` | `PaginacionCursor`: cursor opaco, `page_size=20`, `max=50`, orden `-consumida_at, -id`; respuesta `{data, meta:{limit,next_cursor}}`. |
| `almacenamiento.py` | `borrar_fotos_al_confirmar`: borra objetos **solo** cuando la transacción de BD confirma (evita borrar una foto que luego se conserva). |
| `salud.py` | `GET /health`: DB (ok/error), storage (ok/degraded), visión (breaker), servicio de IA (consulta `/ready` con caché de 15 s; informa, no tumba el health). |
| `throttles.py` | Throttles con nombre para login/registro por ventana. |
| `vistas.py` | Handlers 404/500 con formato de error uniforme. |
| `models.py` | Modelo para la tabla de caché de Django (`django_cache`). |
| `management/commands` | `cargar_catalogos`, `purgar_borradores`, `purgar_fotos_huerfanas`, `crear_usuario_demo`, `crear_totp_staff`, `desactivar_usuario`. |

### 4.3 `panda.identidad` (cuenta, perfil, consentimientos)

**Modelos**

| Modelo | Campos principales | Reglas |
|---|---|---|
| `Usuario` | `id` UUID, `email` único, `is_active`, `is_staff`, `mayor_edad_declarado`, `guardar_fotos`, timestamps | Manager propio; email normalizado; sin `username` |
| `Perfil` | OneToOne con usuario (PK), `edad` (18–100), `sexo`, `peso_kg` (30–300), `estatura_cm` (120–230), `nivel_actividad` | Obligatorio para crear/corregir comidas |
| `Consentimiento` | usuario, `tipo` (privacidad / avisos_salud / procesamiento_terceros), `version`, `aceptado_at` | Versionado; se exige la versión vigente |
| `PreferenciaActividad` | usuario, actividad | Solo actividades activas; se reemplazan en bloque |

**Servicios y reglas**

- `registrar_usuario`: exige mayoría de edad declarada y los tres consentimientos vigentes; falla si el email ya existe.
- `consentimientos_pendientes`: compara lo aceptado con `settings.PANDA["CONSENTIMIENTOS_VIGENTES"]`.
- `reemplazar_preferencias`: valida IDs y reemplaza el conjunto.
- `eliminar_cuenta`: exige contraseña y borra en cascada (perfil, consentimientos, comidas, recomendaciones, preferencias).
- `permisos.TienePerfilYConsentimientos`: RD-01; se usa en estimaciones, texto, items y comidas manuales.

**Endpoints**

| Método | Ruta | Comportamiento |
|---|---|---|
| POST | `/auth/registro` | Crea usuario + sesión, deja cookie `panda_rt`; 10/15 min |
| POST | `/auth/login` | Valida credenciales; 10/15 min; mismo formato de sesión |
| POST | `/auth/refresh` | Lee cookie, rota refresh, devuelve access token de 15 min |
| POST | `/auth/logout` | Invalida refresh y borra cookie |
| GET/PATCH/DELETE | `/usuarios/me` | Ver cuenta; cambiar `guardarFotos`; eliminar cuenta con contraseña |
| GET | `/usuarios/me/exportacion` | Exporta los datos del usuario (JSON) |
| GET/POST | `/consentimientos` | Estado (vigentes, aceptados, pendientes) y aceptación |
| GET/PUT | `/perfil` | Perfil físico |
| GET/PUT | `/perfil/preferencias-actividad` | IDs de actividades favoritas |

**Sesión**

- Access token JWT de 15 min, en memoria del frontend (nunca en `localStorage`).
- Refresh token de 30 días en cookie `panda_rt` (`HttpOnly`, `SameSite=Strict`, `Secure` fuera de dev, `Path=/api/v1/auth`).
- Rotación de refresh con blacklist; reutilización detectada.
- Logout y eliminación de cuenta limpian el token local.

### 4.4 `panda.catalogos` (alimentos y actividades)

| Modelo | Campos | Notas |
|---|---|---|
| `Alimento` | `nombre`, `nombre_normalizado`, `kcal_100g`, `porcion_tipica_g`, `fuente` (curado/FDC/USDA), `fuente_ref`, `alias` (array), `activo` | Índices GIN/trigram; se desactiva, no se borra |
| `Actividad` | `codigo_compendium`, `nombre`, `met`, `met_60`, `intensidad`, `activo` | 95 actividades del compendio 2024; `met_60` para 60+. El `met`/`met_60` canónico se toma al cargar desde `ia-service/data/compendio_*_2024.csv`, así que la recomendación no depende de la IA en tiempo de ejecución |

**Servicios**

- `buscar_alimentos(q, limit)`: autocompletado con `TrigramSimilarity`, búsqueda por nombre normalizado, alias o similitud ≥ 0.3.
- `mapear_nombre(nombre)`: coincidencia exacta por nombre/alias → similitud trigram con `SIMILITUD_MINIMA` (0.40) → `None`.
- `catalogo_actividades()`: objetos de dominio en caché local 10 min; invalidación al cambiar el admin.
- Carga idempotente desde CSV con `cargar_catalogos` (curados + FDC + compendio MET).

**Endpoints**

| Método | Ruta | Comportamiento |
|---|---|---|
| GET | `/alimentos?q=` | Búsqueda con `q` obligatorio; hasta 10 resultados; devuelve `kcal100g` y `porcionTipicaG` |
| GET | `/actividades` | Catálogo activo (id, nombre, met, intensidad) |

**Admin**

- Solo expone catálogos (no datos personales).
- Las actividades y alimentos no se borran: se desactivan.
- En producción exige TOTP para staff (`ADMIN_REQUIERE_OTP=True`).

### 4.5 `panda.comidas` (registro, corrección, historial)

**Modelos**

| Modelo | Campos clave | Invariantes |
|---|---|---|
| `Comida` | UUID, usuario, `estado` (borrador/confirmada), `origen` (foto/manual/texto), `consumida_at`, `foto`, `kcal_total/min/max`, `estimacion_original` JSON, `proveedor_vision`, `modelo_version`, timestamps | `kcal_total` entre 0 y 5000; `min ≤ total ≤ max`; borrador caduca a 24 h |
| `ComidaItem` | UUID, comida, `alimento` (nullable), `nombre`, `porcion_g` (1–2000), `kcal_100g`, `kcal/min/max`, `confianza` (0–1), `origen` (ia/usuario), `fuente_kcal` (catalogo/estimado_ia/usuario), timestamps | Copia de densidad energética: cambiar el catálogo no altera el historial |
| `Correccion` | comida, `item_id` (sin FK, por si el item se elimina), `tipo` (agregar/editar/eliminar), `valor_anterior`, `valor_nuevo`, `created_at` | Auditoría inmutable de cada cambio |

**Servicios**

| Función | Qué hace |
|---|---|
| `crear_comida_desde_foto` | Límite diario, procesa imagen, llama a visión fuera de transacción, guarda borrador + items, foto opcional, recalcula y recomienda |
| `crear_comida_manual` | Crea comida confirmada con items del usuario (catálogo o valores propios) |
| `agregar_item` / `editar_item` / `eliminar_item` | Registran `Correccion`, recalculan y regeneran recomendación; no permiten dejar una comida confirmada sin items (RD-06) |
| `actualizar_comida` | Cambia `consumida_at` y/o confirma (exige al menos un item) |
| `historial` | Comidas confirmadas por defecto, filtros `desde`, `hasta`, `estado`, paginación por cursor |
| `eliminar_comida` / `eliminar_historial` | Borran comidas y fotos asociadas (tras commit) |
| `eliminar_foto` / `url_foto` | Borra o devuelve URL prefirmada (10 min) de la foto |
| `_recalcular` | Suma items, valida tope de 5000 kcal y regenera recomendación |

**Endpoints**

| Método | Ruta | Comportamiento |
|---|---|---|
| POST | `/estimaciones` | Foto multipart; crea comida borrador; `Idempotency-Key`; 5/min; 30/día |
| GET | `/comidas` | Historial confirmado; filtros `desde`, `hasta`, `estado`, `limit`, `cursor` |
| POST | `/comidas` | Comida manual (items ya definidos); `Idempotency-Key` |
| DELETE | `/comidas` | Borra todo el historial; exige header `X-Confirm: eliminar-historial` |
| GET | `/comidas/{id}` | Detalle con items y recomendación embebida |
| PATCH | `/comidas/{id}` | Cambia fecha y/o confirma |
| DELETE | `/comidas/{id}` | Borra una comida y su foto |
| GET | `/comidas/{id}/foto` | Redirige a URL prefirmada; `?redirect=false` devuelve JSON con URL |
| DELETE | `/comidas/{id}/foto` | Borra la foto y deja la comida |
| POST | `/comidas/{id}/items` | Agrega alimento (catálogo o valores propios) |
| PATCH | `/comidas/{id}/items/{item_id}` | Edita porción/nombre/kcal; audita |
| DELETE | `/comidas/{id}/items/{item_id}` | Elimina item; audita; bloquea el último item de una confirmada |
| GET | `/comidas/{id}/correcciones` | Historial de correcciones de la comida |

**Jobs**

- `purgar_borradores`: elimina borradores con más de `BORRADOR_TTL_HORAS` (24 h) y sus fotos.
- `purgar_fotos_huerfanas`: borra de storage fotos sin comida asociada (con `--dry-run`), sin tocar subidas de la última hora.

### 4.6 `panda.estimacion` (puente con la IA)

| Archivo | Responsabilidad |
|---|---|
| `puertos.py` | Contrato `VisionProvider` + `AlimentoDetectado`, `ResultadoVision`, errores transitorio/permanente |
| `fabrica.py` | Elige proveedor por alias (`fake`, `ia_propia`) o ruta de clase y lo envuelve con resiliencia |
| `resiliencia.py` | `CircuitBreaker` (5 fallos/60 s → pausa 30 s) y `ProveedorResiliente` (presupuesto, 1 reintento con jitter, no reintenta si queda poco tiempo) |
| `adaptadores/fake.py` | Proveedor determinista para tests y desarrollo |
| `adaptadores/ia_propia.py` | Llama a `POST {IA_SERVICE_URL}/v1/vision/estimar` con `X-API-Key` y timeout 10 s; mapea totales a un único `AlimentoDetectado` «Platillo (estimado por foto)» |
| `ia_cliente.py` | Cliente de texto, actividad y asistente; timeouts 30 s/10 s/600 s; reintento único en transitorios; reenvía 422 con mensaje de usuario; 401/413/415/4xx → 502 |
| `imagenes.py` | Valida tamaño (10 MB), formato por magic bytes (JPEG/PNG/WebP), mínimo 640×480, corrige orientación, elimina EXIF, re-codifica WebP calidad 80, limita el lado máximo a 1280 |
| `services.py` | `EstimationService`: obtiene proveedor, valida resultado, mapea nombres al catálogo o usa `kcal_100g_estimada`, calcula rangos y conserva la salida cruda |
| `texto.py` | Persiste la comida creada desde texto (borrador, items, topes) |
| `salud_ia.py` | Consulta `/ready` del servicio de IA con timeout 1 s y caché 15 s |
| `views.py` | Endpoints de texto, actividad y asistente |
| `serializers.py` | Entradas/salidas de esos endpoints |

**Reglas de error hacia el usuario**

| Situación | Respuesta |
|---|---|
| IA caída, timeout, 429 o 5xx tras reintento | `503 AI_UNAVAILABLE` |
| Respuesta inválida, 401/403, 4xx de configuración | `502 AI_BAD_RESPONSE` |
| El servicio entiende pero no hay comida | `422 NO_FOOD_DETECTED` / `SIN_COMIDA` |
| Texto no interpretable | `422 TEXT_NOT_UNDERSTOOD` |
| Ningún ingrediente encontrado en BAM/USDA | `422 FOOD_NOT_FOUND` |

### 4.7 `panda.recomendacion` (persistencia de la recomendación)

- **Modelos:** `Recomendacion` (OneToOne con comida, `kcal_objetivo`, `peso_kg_usado`, `formula_version`) y `RecomendacionItem` (actividad, orden, duración, sesiones, kcal estimadas, `es_preferida`).
- **Servicio:** `regenerar_recomendacion(comida, perfil)` lee preferencias, llama al dominio con `met-neto-v2`, borra la recomendación anterior y crea la nueva en la misma transacción.
- **Estado:** la app **no está montada** en `config/urls.py` y su `views.py` está vacío. La recomendación se expone **embebida** en `GET /comidas/{id}` mediante el serializer de comidas. Esto es intencional en el MVP, pero conviene documentarlo como deuda: no existe `GET /comidas/{id}/recomendacion` como ruta propia.

### 4.8 `panda.dominio` (fórmulas puras, sin framework)

**`calorias.py`**

- `FuenteKcal`: `catalogo`, `estimado_ia`, `usuario`.
- `ParametrosRango`: base 0.15, pendiente 0.30, mínimo 0.15, máximo 0.45, extra IA 0.15, usuario 0.10, confianza de revisión 0.50.
- `calcular_item(EntradaItem)`: kcal = gramos × kcal_100g / 100; rango según fuente y confianza; `requiere_revision` si la fuente es IA o la confianza es baja.
- `totalizar(...)`: suma y redondea; garantiza `min ≤ total ≤ max`.
- `redondear`: half-up (no bancario).

**`recomendacion.py`**

- `FORMULA_VERSION = "met-neto-v2"`.
- `K_ADULTOS = 3.5`, `K_MAYORES = 2.7`, `EDAD_ADULTO_MAYOR = 60`.
- `kcal_por_minuto = (MET − 1) × K(edad) × peso / 200` (modo neto).
- `met_para(actividad, edad)`: usa `met_60` si la persona tiene 60+ y existe.
- `INTENSIDADES_PERMITIDAS` por nivel (sedentario, ligero, moderado, alto).
- `planificar`: redondea a múltiplos de 5, limita a 90 min continuos, fracciona en sesiones de 45, tope 180 min.
- `recomendar`: ordena preferidas primero, luego MET y nombre; máximo 5 actividades; mensaje neutral sin culpa (RN-04).

**`texto.py`**

- `normalizar`: minúsculas, sin acentos, espacios colapsados. Lo usan catálogos y búsqueda.

> **Por qué importa:** este paquete se puede probar sin base de datos ni Django y tiene un umbral de cobertura ≥ 80 % en CI. Es la garantía de que las fórmulas no se rompen al cambiar la API.

### 4.9 Modelo de datos actual (ER)

```mermaid
erDiagram
    USUARIO ||--|| PERFIL : tiene
    USUARIO ||--o{ CONSENTIMIENTO : otorga
    USUARIO ||--o{ PREFERENCIA_ACTIVIDAD : elige
    ACTIVIDAD ||--o{ PREFERENCIA_ACTIVIDAD : preferida_en
    USUARIO ||--o{ COMIDA : registra
    COMIDA ||--o{ COMIDA_ITEM : contiene
    ALIMENTO |o--o{ COMIDA_ITEM : referencia
    COMIDA ||--o{ CORRECCION : audita
    COMIDA ||--o| RECOMENDACION : genera
    RECOMENDACION ||--o{ RECOMENDACION_ITEM : contiene
    ACTIVIDAD ||--o{ RECOMENDACION_ITEM : se_usa_en
```

**Integridad y rendimiento**

- Restricciones `CHECK` para kcal, porciones, confianza, rangos y coherencia min/total/max.
- `ON DELETE` explícito: cascada en datos del usuario; `PROTECT` en catálogos referenciados.
- Índices GIN/trigram para búsqueda de alimentos; índice por usuario/fecha para historial.
- UUID en todo lo expuesto por la API (no enumerable).
- `estimacion_original` guarda la salida cruda de la IA para auditar errores de identificación.

### 4.10 Contrato HTTP actual

> **Aviso:** `docs/ENDPOINTS_BACKEND.md` fue generado desde una rama anterior (`feature/SCRUM-739-cliente-ia-backend`) y **no incluye** historial, borrado, exportación ni estimación por foto. La tabla siguiente refleja el código en `3619320e` y es la fuente de verdad operativa.

**Base:** `http://localhost:8000/api/v1` · **JSON camelCase** · **sin barra final** · `Authorization: Bearer <accessToken>`.

| # | Método | Ruta | Auth | Límite | Para qué |
|---|---|---|---|---|---|
| 1 | POST | `/auth/registro` | No | 10/15 min | Crear cuenta y sesión |
| 2 | POST | `/auth/login` | No | 10/15 min | Iniciar sesión |
| 3 | POST | `/auth/refresh` | Cookie | 60/min | Renovar access token |
| 4 | POST | `/auth/logout` | Sí | 60/min | Cerrar sesión |
| 5 | GET | `/usuarios/me` | Sí | 60/min | Datos de la cuenta |
| 6 | PATCH | `/usuarios/me` | Sí | 60/min | Cambiar «guardar mis fotos» |
| 7 | DELETE | `/usuarios/me` | Sí | 60/min | Eliminar cuenta (contraseña) |
| 8 | GET | `/usuarios/me/exportacion` | Sí | 60/min | Exportar datos |
| 9 | GET | `/consentimientos` | Sí | 60/min | Estado de avisos |
| 10 | POST | `/consentimientos` | Sí | 60/min | Aceptar avisos |
| 11 | GET | `/perfil` | Sí | 60/min | Ver perfil físico |
| 12 | PUT | `/perfil` | Sí | 60/min | Guardar perfil físico |
| 13 | GET | `/perfil/preferencias-actividad` | Sí | 60/min | Ver favoritas |
| 14 | PUT | `/perfil/preferencias-actividad` | Sí | 60/min | Guardar favoritas |
| 15 | GET | `/alimentos?q=` | Sí | 60/min | Buscar alimentos |
| 16 | GET | `/actividades` | Sí | 60/min | Catálogo de actividades |
| 17 | POST | `/estimaciones` | Sí + perfil/consentimientos | 5/min · 30/día | Foto → comida borrador |
| 18 | GET | `/comidas` | Sí | 60/min | Historial paginado |
| 19 | POST | `/comidas` | Sí + perfil/consentimientos | 60/min | Comida manual |
| 20 | DELETE | `/comidas` | Sí | 60/min | Borrar historial (`X-Confirm`) |
| 21 | GET | `/comidas/{id}` | Sí | 60/min | Detalle + recomendación |
| 22 | PATCH | `/comidas/{id}` | Sí | 60/min | Editar fecha / confirmar |
| 23 | DELETE | `/comidas/{id}` | Sí | 60/min | Borrar comida |
| 24 | GET | `/comidas/{id}/foto` | Sí | 60/min | URL prefirmada / redirect |
| 25 | DELETE | `/comidas/{id}/foto` | Sí | 60/min | Borrar foto |
| 26 | POST | `/comidas/{id}/items` | Sí + perfil/consentimientos | 60/min | Agregar alimento |
| 27 | PATCH | `/comidas/{id}/items/{itemId}` | Sí + perfil/consentimientos | 60/min | Editar alimento |
| 28 | DELETE | `/comidas/{id}/items/{itemId}` | Sí + perfil/consentimientos | 60/min | Eliminar alimento |
| 29 | GET | `/comidas/{id}/correcciones` | Sí | 60/min | Auditoría de cambios |
| 30 | POST | `/comidas/texto` | Sí + perfil/consentimientos | 5/min | Texto → comida borrador (IA) |
| 31 | GET | `/actividad/catalogo` | Sí | 60/min | Actividades según edad (IA) |
| 32 | POST | `/actividad/calcular` | Sí | 60/min | Minutos para unas kcal (IA) |
| 33 | POST | `/asistente` | Sí | 20/min | Asistente conversacional (IA) |

**Fuera de `/api/v1`:** `GET /health` (sin auth), `/admin-dev/` (admin), `/api/schema`, `/api/docs`, `/api/redoc` (solo DEBUG/staging).

### 4.11 Errores, idempotencia, paginación y límites

- **Formato de error único:** `{"error": {"code": "...", "message": "...", "details": [...], "requestId": "..."}}`. `message` se puede mostrar tal cual.
- **Idempotencia:** `POST /estimaciones` y `POST /comidas` aceptan `Idempotency-Key`; la respuesta se replica si llega la misma clave.
- **Paginación:** cursor opaco; `next_cursor` en `meta`; no hay offset.
- **Throttling:** 60/min general; 5/min estimaciones y texto; 20/min asistente; 10/15 min login/registro.
- **Confirmación destructiva:** borrar todo el historial exige `X-Confirm: eliminar-historial`.
- **Límites de dominio:** 30 estimaciones por foto cada 24 h; 20 items por comida; 5000 kcal por comida; 2000 g por item; 10 MB por foto.

### 4.12 OpenAPI

- `backend/openapi.yaml` existe y CI lo regenera/valida con `python manage.py spectacular --file /tmp/openapi.yaml --validate --fail-on-warn`; si `VALIDAR_OPENAPI=true`, además compara con el versionado.
- `docs/ENDPOINTS_BACKEND.md` es documentación humana, no el contrato formal.
- **Deuda:** el archivo versionado puede quedar desfasado si se agregan rutas sin regenerarlo; el chequeo solo se activa con la variable.

---

## 5. Servicio de IA, elemento por elemento

### 5.1 Rol y frontera

- **Qué es:** un servicio FastAPI independiente que sirve el modelo de visión entrenado, la estimación por texto, el cálculo de actividad y el asistente.
- **Qué no es:** no tiene usuarios, no emite JWT, no guarda fotos, resultados ni conversaciones. Solo lo llama el backend con `X-API-Key`.
- **Por qué está separado:** permite escalar el componente más costoso (RNF-05), aislar fallos del modelo y reemplazarlo sin tocar Django.
- **Versión:** 0.2.0 (2026-12-05).

### 5.2 Arranque y estado (`main.py`, `estado.py`, `salud.py`)

Al arrancar (`lifespan`), carga en segundo plano y de forma serializada (transformers no es thread-safe al importar):

1. Compendios de actividad (CSV, instantáneo).
2. Métricas del test (`test_metrics.json`) para el rango ±%MAE.
3. BAM (Excel/CSV) y cliente USDA (si hay clave).
4. Modelo de visión: descarga/verifica `best.pt` por SHA-256 y lo carga.
5. Filtro «¿es comida?» (si `IA_FILTRO_COMIDA=siglip`).
6. LLM (falso / OpenAI-compatible / transformers).

- `GET /health` responde desde el primer momento.
- `GET /ready` responde `503` hasta que los componentes críticos están listos; informa el resumen por componente y las fuentes de texto (BAM con N filas, USDA activo/desactivado).
- `GET /metrics` expone métricas Prometheus.

### 5.3 Seguridad y límites (`seguridad.py`, `limite.py`)

- `X-API-Key` obligatoria en todas las rutas `/v1/*`; comparación en tiempo constante (`hmac.compare_digest`) contra una lista de claves (permite rotación).
- Si no hay claves configuradas, el servicio **cierra todo** (nunca queda abierto por error).
- Límite de cuerpo de 10 MB + margen multipart, aplicado antes de leer el cuerpo (`413`).
- No se registran cuerpos, fotos, descripciones, mensajes, query strings ni la API key.

### 5.4 Visión (`app/vision/`)

| Elemento | Detalle |
|---|---|
| Modelo | `siglip2-caloriek-n5k` v1: SigLIP2 base patch16 224 + cabeza CalorieK (LayerNorm → 768 → 256 → 5, softplus) |
| Qué estima | Totales del platillo: calorías, masa, grasa, carbohidratos y proteína |
| Qué **no** hace | No identifica alimentos individuales, no detecta por sí solo si la foto no es comida (hay filtro opcional), no estima por porción |
| Pesos | `best.pt` 375 MB, SHA-256 `95cff051...c1c7c6`; se verifica en cada arranque; versión = primeros 12 caracteres del hash |
| Datos | Nutrition5k (cámara cenital RGB), train 2 494, val 261, test 507 |
| Resultados | %MAE calorías 17.4 %, masa 16.2 %, grasa 25.9 %, carbohidratos 23.1 %, proteína 23.3 %; medio 21.2 % |
| Rango | `valor × (1 ± %MAE)` por nutriente; para calorías ±17.4 % |
| Preprocesamiento | RGB [0,1] → 224×224 con antialias → normalización (x − 0.5)/0.5 |
| Validación de imagen | Tamaño, magic bytes (JPEG/PNG/WebP), mínimo 640×480, limpieza de metadatos |
| Filtro de comida | Opcional (`IA_FILTRO_COMIDA=siglip`), SigLIP2; umbral 0.5; apagado por defecto |
| Respuesta | `{modelo:{nombre,version}, nutrientes:{...}, avisos:[...], latencia_ms}` |
| Errores | 401, 413, 415, 422 (imagen pequeña / sin campo / NO_FOOD), 503 (modelo no listo) |

**Limitaciones documentadas:**

1. Dominio Nutrition5k (platillos de cafetería de EE. UU., cenital, luz fija): el error real en Panda puede ser mayor.
2. Solo totales: choca con el contrato `VisionProvider` y con AD-06 (ver §13).
3. No rechaza fotos que no son comida por sí mismo.
4. Licencias por confirmar (Nutrition5k y CalorieK).

### 5.5 Texto (`app/texto/`)

Pipeline:

1. **Extracción con Qwen** (`extraccion.py`): convierte la descripción libre en ingredientes con gramos y si la porción fue indicada o estimada; salida validada con Pydantic. El LLM es inyectable (`openai`, `transformers` o `falso`).
2. **Búsqueda** (`busqueda.py`): BAM primero; si no hay coincidencia, USDA; el LLM puede elegir entre candidatos.
3. **Composición** (`bam.py`, `usda.py`): valores por 100 g; USDA con caché SQLite de 30 días.
4. **Servicio** (`servicio.py`): multiplica por gramos, suma totales, arma fuentes, no encontrados y avisos. Si no hay ningún alimento, `422 FOOD_NOT_FOUND`; si el texto no se entiende, `422 TEXT_NOT_UNDERSTOOD`.
5. **Respuesta:** alimentos con kcal/macros, `porcion` (`indicada`/`estimada`), `fuente` (`BAM` o `USDA <tipo> #<id>`), totales y avisos.

**Requisito de datos:** `data/BAM.xlsx` no se versiona; sin él solo funciona USDA. `IA_USDA_API_KEY` es necesaria para el respaldo.

### 5.6 Actividad (`app/actividad/`)

- **Compendios:** CSV 2024 de adultos (99 actividades) y adultos mayores (99), exportados desde el notebook; el backend consume esos mismos CSV al cargar catálogos.
- **Fórmula:** `kcal/min = (MET − 1) × K × peso / 200` (neto) o `MET × K × peso / 200` (bruto); `K = 3.5` (<60) o `2.7` (≥60). Redondeo half-up.
- **Reglas:** límite de 90 min continuos, texto de tiempo legible; `neto` por defecto `true`.
- **Endpoints:** `GET /v1/actividad/catalogo?edad=&categoria=` y `POST /v1/actividad/calcular`.
- **Estado:** el ADR-01 propone que el backend sea la fuente única y que `/v1/actividad/*` quede solo para `/demo`; **eso no se ha ejecutado** (el backend sigue llamando a la IA).

### 5.7 Asistente (`app/asistente/`)

- **Dos pasos:** (1) clasificar si la pregunta está en tema; (2) responder con reglas de producto.
- **Contexto:** perfil (edad, sexo, peso, estatura, nivel) y comidas de las últimas 24 h con sus kcal; sin fotos, IDs ni correo.
- **Reglas del prompt:** no recomendar comer menos, saltarse comidas, ayunar ni «compensar» con restricción; no diagnosticar; remitir a un profesional ante síntomas, embarazo o relación difícil con la comida; no inventar comidas.
- **Fuera de tema:** respuesta fija de redirección y `enTema=false`.
- **Persistencia:** ninguna; el backend no guarda el historial de chat.

### 5.8 LLM (`app/llm.py`)

| Modo | Uso | Notas |
|---|---|---|
| `falso` | Desarrollo/pruebas | Reconoce patrones simples («150 g de arroz») sin modelo |
| `openai` | Ollama / vLLM | Recomendado para producción; proceso aparte |
| `transformers` | Qwen dentro del proceso | Requiere GPU y ~8 GB de RAM; no recomendado en el mismo proceso |

Modelo por defecto: `Qwen/Qwen3-4B-Instruct-2507` (Ollama: `qwen3:4b-instruct-2507-q4_K_M`).

### 5.9 Observabilidad (`app/observabilidad.py`)

- Un JSON por línea: método, **plantilla** de ruta, status, duración y `request_id`; nunca cuerpos ni datos personales.
- Métricas: `ia_peticiones_total`, `ia_latencia_segundos` (histograma), `ia_listo`.
- Alertas Prometheus: `/ready` caído 2 min, 5xx > 5 % en 5 min, p95 de visión > 10 s.
- `GET /metrics` solo en red privada.

### 5.10 Despliegue del servicio

- Imágenes `panda-ia:cpu` y `panda-ia:gpu`; un worker de uvicorn por defecto.
- `best.pt` en volumen `modelos`, se descarga una vez y se verifica en cada arranque.
- Staging/Producción: `deploy/docker-compose.prod.yml`, red privada sin puertos publicados, Ollama y Prometheus.
- **Decisión de host (ADR-IA-01, propuesta):** visión en CPU (2 vCPU/2 GB; p95 3.02 s con 10 usuarios, muy por debajo del corte de 10 s); LLM en proceso aparte; medir Qwen en el host real antes de abrir texto/asistente. GPU para todo desde el inicio se descartó por costo; API externa de LLM se descartó por privacidad.

### 5.11 Estado del modelo y pendientes no-code

- `best.pt` **aún no publicado** en el release `modelo-v1` (está en Drive).
- Faltan las 10 fotos de regresión y `esperado.json` (T-214).
- Falta correr `scripts/evaluar_texto.py` con Qwen y clave USDA (T-219).
- Falta subir `BAM.xlsx` a `data/` (T-215).
- Falta desplegar el compose de producción y medir Qwen (T-227).
- Falta aprobar el contrato de visión (SCRUM-768) y actualizar AD-06.

---

## 6. Frontend, elemento por elemento

### 6.1 Stack y estructura

- **React 18.3** + **Vite 8** + **React Router 7**; iconos `lucide-react`; sin framework de UI (CSS propio/módulos).
- `src/pages` por área; `src/components` layouts y piezas; `src/context/MealDraft.jsx` para el borrador; `src/lib` clientes de API.
- `vite.config.js` usa `envDir: '..'` para leer el `.env` de la raíz.
- Scripts: `npm run dev`, `build`, `preview`. **No hay lint ni tests de frontend.**

### 6.2 Rutas

| Ruta | Pantalla | Acceso |
|---|---|---|
| `/` | Landing | Público |
| `/registro`, `/acceso`, `/recuperar` | Registro, login, recuperación | Público |
| `/avisos/:slug` | Avisos legales | Público |
| `/onboarding` | Consentimientos + perfil + preferencias | Autenticado (flujo inicial) |
| `/inicio` | Panel del día | Privado |
| `/historial` | Historial de comidas | Privado |
| `/comidas/:id` | Detalle de comida | Privado |
| `/comidas/:id/actividad` | Recomendación de actividad | Privado |
| `/comidas/nueva` | Elegir método (foto/manual) | Privado |
| `/comidas/nueva/foto` | Captura/carga | Privado |
| `/comidas/nueva/analizando` | Estado de análisis | Privado |
| `/comidas/nueva/revision` | Revisión de items | Privado |
| `/comidas/nueva/buscar` | Buscar alimento | Privado |
| `/comidas/nueva/item/:id` | Editar item | Privado |
| `/comidas/nueva/confirmar` | Confirmar | Privado |
| `/ajustes` y subrutas | Perfil, actividades, privacidad, borrar historial, borrar cuenta | Privado |
| `*` | Redirección a `/` | — |

`ProtectedLayout` intenta restaurar la sesión con `POST /auth/refresh` al montar; si falla, redirige a `/acceso`. Escucha el evento `panda:sesion-expirada`.

### 6.3 Sesión y cliente HTTP (`lib/api.js`)

- `accessToken` **solo en memoria**; nunca en storage.
- `send(method, path, body, retry, extraHeaders)`:
  - Añade `Authorization` y `Content-Type` (salvo `FormData`).
  - `credentials: 'include'` para la cookie de refresh.
  - En `401` (fuera de `/auth/*`) intenta refresh **una vez** y reintenta la petición; si falla, limpia el token y emite `panda:sesion-expirada`.
  - `204` → `null`; errores → `ApiError` con `status`, `code`, `message`, `details`, `requestId`.
- `restoreSession()` se usa al abrir la app.
- `api.login/register/getActividades` son atajos.

### 6.4 Flujo de captura y borrador (`MealDraft.jsx`)

- Estado: `origen`, `comidaId`, `foto` (File), `fotoUrl` (object URL revocada al reemplazar), `items`, `deletedItemIds`.
- `newItem(raw, origen)` normaliza el item del backend; guarda `original` para detectar cambios.
- `calc(item)` calcula kcal y margen; `totals(items)` suma y redondea a la decena dentro del rango.
- `setItems` detecta items eliminados y los acumula en `deletedItemIds`.
- `setComidaId` reinicia items y eliminados al crear una comida nueva.
- El proveedor envuelve solo las rutas de `/comidas/nueva*` para aislar el borrador.

### 6.5 Pantallas y clientes por área

| Pantalla / cliente | Qué hace |
|---|---|
| `mealsApi.getHoy` | `GET /comidas?desde=AAAA-MM-DD&hasta=AAAA-MM-DD&limit=50` con la fecha local de hoy; devuelve comidas y placeholders de metas/macros (aún no existen) |
| `mealsApi.analyze` | `POST /estimaciones` con `FormData` e `Idempotency-Key` |
| `mealsApi.save` | Comida manual (`POST /comidas`) o sincronización de items (`PATCH/POST/DELETE`) y confirmación (`PATCH`) |
| `mealsApi.searchAlimentos` | `GET /alimentos?q=&limit=8` |
| `mealsApi.getComida` / `getRecomendacion` | `GET /comidas/{id}`; la recomendación viene embebida |
| `mealsApi.deleteComida` | `DELETE /comidas/{id}` |
| `mealsApi.getHistorial` | `GET /comidas?cursor=` |
| `mealsApi.askHelp` | `POST /asistente` |
| `userApi` | Cuenta, perfil, preferencias, consentimientos, borrar historial/cuenta, logout |
| `Historial.jsx` | Lista paginada y borrado |
| `ComidaDetalle.jsx` | Detalle, items y correcciones |
| `Recomendacion.jsx` | Actividades con duración y sesiones |
| `Ajustes/*` | Perfil, preferencias, privacidad, eliminación |

### 6.6 Modo mock

- `VITE_USE_MOCK=true` está documentado en `.env.example` y en `docs/GUIA_LEVANTAMIENTO.md`.
- **Estado real:** `src/data/mocks.js` y `src/lib/mockStore.js` existen, pero **ningún módulo los importa**; `api.js` no consulta `VITE_USE_MOCK`. Por tanto, el modo mock **no está cableado** en el código actual (solo quedan los datos y comentarios). Es una deuda menor pero engañosa para quien lea la guía.

### 6.7 Estado actual y deuda del frontend

- El flujo principal (registro → onboarding → foto → revisión → confirmación → recomendación → historial) está implementado y alineado con las rutas reales del backend (incluida `POST /estimaciones`, que el documento de endpoints antiguo daba por inexistente).
- La pantalla de recuperación de contraseña llama a `api.requestReset`, **que no existe** en `lib/api.js`. El `catch` silencioso hace que la UI muestre “enlace enviado” aunque no se haya llamado a nada. No hay endpoint de recuperación en el backend. ⚠️
- La carpeta `src/api/` contiene un cliente legacy (`cliente.js`, `auth.js`) que no se usa; conviene eliminarla o justificarla.
- Las estadísticas por periodo, metas de peso, hidratación y avisos de superación **no** están implementadas (coherente con el roadmap).
- No hay manejo de accesibilidad ni i18n más allá de `es-mx`; los textos están en español directamente en los componentes.

---

## 7. Datos y almacenamiento

### 7.1 Principios

1. **PostgreSQL es la fuente de verdad** para usuarios, perfiles, catálogos, comidas, correcciones y recomendaciones.
2. **Las fotos no viven en la BD:** solo se guarda la clave del objeto en storage (R2, local o memoria en pruebas).
3. **La estimación original es inmutable:** se guarda una vez en `Comida.estimacion_original`; cada cambio del usuario crea una fila en `Correccion`.
4. **Los catálogos no se borran:** se desactivan (`activo=False`) para no romper historial.
5. **Los IDs expuestos son UUID**; los catálogos usan enteros internos porque no son sensibles.

### 7.2 Reglas de integridad destacadas

- `Comida`: kcal 0–5000; `min ≤ total ≤ max`; estado y origen válidos.
- `ComidaItem`: porción 1–2000 g; confianza 0–1; kcal coherentes; `fuente_kcal` y `origen` válidos.
- `Perfil`: edad 18–100; peso 30–300; estatura 120–230; nivel válido.
- `RecomendacionItem`: duración y sesiones positivas; una recomendación por comida.
- Índices: GIN/trigram en alimentos; compuesto por usuario y fecha de consumo; UUID como PK.

### 7.3 Fotos

- Se procesan en el backend: tamaño, formato por contenido, resolución, orientación, EXIF fuera, WebP 80.
- Se guardan solo si `guardar_fotos = true`; si el storage falla, la comida se crea sin foto.
- Se sirven con URL prefirmada de 10 min (R2) o mediante `/media` en local.
- Se borran al eliminar la comida, el historial o la cuenta; el job semanal limpia huérfanas.

### 7.4 Retención y borrado

| Dato | Regla |
|---|---|
| Comidas en borrador | Se eliminan a las 24 h (`purgar_borradores`) |
| Fotos huérfanas | Limpieza semanal (`purgar_fotos_huerfanas`) |
| Comida confirmada | Persiste hasta que la persona la borre o elimine su cuenta |
| Cuenta | Borrado en cascada con contraseña; incluye fotos |
| Historial completo | `DELETE /comidas` con confirmación explícita |
| Exportación | `GET /usuarios/me/exportacion` |

### 7.5 Respaldos

- El README declara respaldos diarios con 7 días de retención. **No hay configuración de respaldos en el repositorio**; es una tarea de infraestructura/operación, no de código. Debe verificarse en el entorno real.

---

## 8. Seguridad, privacidad y cumplimiento

### 8.1 Autenticación y sesión

- JWT de acceso de 15 min; refresh de 30 días en cookie `HttpOnly`, `SameSite=Strict`, `Secure` en producción.
- Rotación de refresh con blacklist y detección de reutilización.
- Access token solo en memoria del navegador.
- Contraseñas con Argon2id; validadores de fortaleza; nunca en texto plano.
- Rate limit específico para login/registro (10/15 min).

### 8.2 Autorización

- Cada recurso se filtra por `usuario` en la consulta; un UUID ajeno devuelve 404, no 403 (no filtra existencia).
- `TienePerfilYConsentimientos` bloquea crear/corregir comidas sin perfil o con avisos pendientes.
- El admin está restringido a catálogos y usuarios; en producción exige TOTP.
- Pruebas IDOR en la suite (`backend/tests/api/test_autorizacion.py`) y umbral de cobertura del dominio.

### 8.3 Privacidad de datos sensibles

- Solo mayores de 18 años declarados y con los tres avisos vigentes pueden registrar comidas.
- Fotos: acceso solo del propietario, URL firmada temporal, borrado inmediato al eliminar.
- “Guardar mis fotos” es opt-in/opt-out por usuario; si está apagado, la foto no se persiste.
- Logs sin datos personales: ni correos, ni textos, ni cuerpos, ni query strings, ni API keys.
- Sentry con `send_default_pii=False`.
- El servicio de IA no guarda nada y no se expone públicamente.
- Exportación y eliminación de cuenta cubren los derechos de acceso y supresión.

### 8.4 Superficie de ataque y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Fuerza bruta de credenciales | Rate limit + Argon2id + mensajes genéricos |
| Robo de refresh token | Cookie HttpOnly/Secure/SameSite + rotación + blacklist |
| IDOR | Filtrado por usuario + UUID + pruebas |
| Subida de archivos maliciosos | Validación por magic bytes, re-codificación, límite de píxeles, sin EXIF |
| Inyección/abuso de IA | API key servicio-servicio, timeouts, circuit breaker, límites diarios |
| Fuga por logs | structlog JSON sin PII, plantillas de ruta en IA |
| Abuso de coste | Throttling + 30 estimaciones/día + límite de cuerpo |
| Borrado accidental | `X-Confirm` en borrado de historial; confirmación de contraseña para cuenta |

---

## 9. Infraestructura, CI/CD y operación

### 9.1 Docker Compose

- **Stack local:** `db`, `ia`, `api`; perfiles `web`, `llm`, `test`.
- **Arranque del backend:** migraciones → `cargar_catalogos` → `crear_usuario_demo` → `runserver`.
- **Healthchecks:** Postgres y API/IA según compose; `api` espera a `db`; `ia` puede tardar en estar `ready` por la carga del modelo.
- **Volúmenes:** `pgdata`, `modelos` (best.pt y caché USDA), `hf-cache`, `ollama`, `web-node-modules`.
- **GPU:** `docker-compose.gpu.yml` para la variante con GPU.

### 9.2 CI (GitHub Actions)

| Workflow | Qué hace |
|---|---|
| `backend-ci.yml` | Postgres 16 de servicio; ruff check/format, mypy, lint-imports, `makemigrations --check`, pytest con cobertura, umbral 80 % en `panda/dominio`; valida OpenAPI si `VALIDAR_OPENAPI=true` |
| `ia-ci.yml` | ruff, pytest (`not regresion`), prueba de alertas Prometheus, build de la imagen CPU y arranque con `/health` |
| `integracion-local.yml` | `.env` efímero, `docker compose up --wait db ia`, pruebas de IA, contrato backend↔IA, humo HTTP, logs si falla, apagado |
| `codeql.yml` | Análisis estático de seguridad |
| `rama-origen.yml` | Bloquea PRs a `main` que no vengan de `develop` o `hotfix/*` |

**Calidad backend (local, igual que CI):**

```bash
cd backend
ruff check . && ruff format --check .
mypy panda config
lint-imports
python manage.py makemigrations --check --dry-run
pytest --cov=panda --cov-report=term-missing
coverage report --include="panda/dominio/*" --fail-under=80
```

**Calidad IA:**

```bash
cd ia-service
ruff check . && ruff format --check .
pytest -q -m "not regresion"
promtool test rules deploy/prometheus/alertas_test.yml
```

**Integración:**

```bash
docker compose --profile test run --rm ia-pruebas
docker compose --profile test run --rm integracion
python scripts/humo_local.py
```

> En esta revisión **no se ejecutaron** las suites; el documento describe la configuración y los archivos existentes, no un resultado de ejecución.

### 9.3 Pruebas

- **Backend:** 27 archivos de prueba por área (`api`, `admin`, `comun`, `db`, `dominio`, `estimacion`, `integracion`, `jobs`, `catalogos`). Incluyen auth, autorización/IDOR, comidas, correcciones, historial/exportación, borrado, esquema, calorías, recomendación, visión, resiliencia, contrato con IA y jobs.
- **IA:** 11 archivos de prueba: visión (modelo, imagen, rango, API), texto (BAM, USDA, extracción, contrato), actividad, asistente, LLM, pesos, observabilidad, alertas y carga.
- **Regresión del modelo:** marcador `regresion`, requiere pesos reales y 10 fotos; no corre en CI normal.
- **Frontend:** sin pruebas automatizadas.

### 9.4 Observabilidad

- **Backend:** `/health` con checks; logs JSON; Sentry opcional en prod; `X-Request-Id`.
- **IA:** `/health`, `/ready`, `/metrics`, logs JSON por petición y alertas Prometheus.
- **Pendiente:** no hay trazas distribuidas ni correlación de `request_id` entre backend e IA en la respuesta (el backend genera el suyo y la IA el propio). Es una mejora natural para la siguiente fase.

### 9.5 Entornos

| Entorno | Backend | IA | DB | Notas |
|---|---|---|---|---|
| Local | `config.settings.dev` | `IA_MODELO=falso` por defecto | Postgres compose | `DEBUG=true` |
| Test/CI | `config.settings.test` | modelo falso / SigLIP diminuto | Postgres efímero | Storage memoria, MD5, cache locmem |
| Staging | `config.settings.prod` | CPU + Ollama | Postgres gestionado | Pendiente de levantar |
| Producción | `config.settings.prod` | CPU (decisión propuesta) | Postgres gestionado | Pendiente de levantar |

---

## 10. Estado actual real

### 10.1 Inventario de incrementos (PRs)

Los documentos en `docs/pr/` son la bitácora más fiel del avance. Agrupados por área:

| Área | PRs / historias | Estado |
|---|---|---|
| Fundaciones | 630 esqueleto backend, 631 núcleo común, 632 esquema BD, 427 CI | ✅ |
| Identidad | 444 JWT, 633 API cuenta/perfil, 455 desactivar usuarios, 456 eliminar cuenta | ✅ |
| Catálogos | 431 carga de catálogos, 634 API catálogos, 641 admin con 2FA | ✅ |
| Dominio | 435 calorías y rangos, 445 gasto MET neto, 447 recomendación segura | ✅ |
| Comidas | 437 foto segura, 451 registrar comidas, 454 eliminar comidas, 638 correcciones, 639 historial/exportación, 640 retención | ✅ |
| Visión | 635 puerto, 636 servicio de estimación, 637 adaptador real, 768 contrato (pendiente de aprobación) | 🟡 |
| Texto | 737 texto con IA, 739 cliente IA en backend | ✅ |
| Actividad/asistente | 457 asistente, 738 actividad, 775/800 ADR-01 | 🟡 (ADR propuesto; endpoints siguen en IA) |
| IA/infra | 734 salud, 736 visión, 740 despliegue/monitoreo, 764 ADR host | 🟡 (publicación y despliegue pendientes) |
| Calidad | 642 autorización/cobertura, 773 pruebas compose | ✅ |

### 10.2 Qué funciona hoy de punta a punta

1. Registro, login, refresh, logout y recuperación de sesión.
2. Onboarding con consentimientos versionados, perfil físico y preferencias.
3. Foto → estimación → borrador → revisión → corrección → confirmación.
4. Texto → ingredientes → BAM/USDA → borrador → confirmación.
5. Recomendación de actividad calculada y persistida por comida.
6. Historial paginado, detalle, foto, correcciones, exportación y borrado.
7. Asistente conversacional con contexto del día y filtro de tema.
8. Admin de catálogos y usuarios; jobs de retención.
9. Salud y métricas del backend y del servicio de IA.
10. Contrato backend↔IA probado en CI con compose.

### 10.3 Discrepancias documento ↔ código (importante)

| # | Discrepancia | Evidencia | Impacto |
|---|---|---|---|
| D1 | `docs/ENDPOINTS_BACKEND.md` está desactualizado: no lista `/estimaciones`, historial, borrado, exportación ni eliminación de cuenta; y presenta como “no existe” cosas que ya existen | El documento declara haberse generado en `feature/SCRUM-739`; el código actual tiene 33 rutas | Confunde a frontend y a nuevos integrantes |
| D2 | El README marca como pendientes onboarding, foto, recomendación, historial y asistente; el código ya los tiene | Roadmap del README vs PRs 6xx y rutas actuales | Mala primera impresión; parece que no hay avance |
| D3 | ADR-01 propone que el backend sea la fuente única de actividad y que `/v1/actividad/*` quede solo para demo; el backend **sigue llamando a la IA** en `/actividad/catalogo` y `/actividad/calcular` | `panda/estimacion/views.py` usa `ClienteIA`; ADR tarea 3 pendiente | Dos motores con resultados distintos; depende de la IA para una pantalla que debería funcionar sin red |
| D4 | El contrato de visión (Opción A) está implementado en el adaptador pero **no aprobado**; AD-06 sigue diciendo que las kcal las calcula Panda | `ia-service/docs/contrato-vision.md` §6; `ia_propia.py` | El diseño formal y el código no coinciden |
| D5 | RF-03/RF-04 piden identificación y desglose por alimento; el modelo devuelve totales | `FICHA_MODELO.md`; adaptador crea un único ítem | La UI de revisión por alimento no puede cumplirse con el modelo actual |
| D6 | `panda/recomendacion` no está en `config/urls.py` y su `views.py` está vacío, pero el README/arquitectura hablan de “recomendaciones” como módulo | `config/urls.py`; `recomendacion/views.py` | No hay API propia de recomendación; solo embebida |
| D7 | El modo mock (`VITE_USE_MOCK`) está documentado pero no cableado; `mocks.js`/`mockStore.js` no se importan | Búsqueda de imports en `frontend/src` | La guía promete algo que no ocurre |
| D8 | `docs/DISENO_BASE_DE_DATOS.pdf` se enlaza desde el README pero no existe en `docs/` | Listado de `docs/` | Enlace roto |
| D9 | La recuperación de contraseña no existe ni en API ni en cliente; la pantalla simula éxito | `Forgot.jsx` llama a `api.requestReset` inexistente | Funcionalidad fantasma; posible confusión de usuario |
| D10 | El README afirma roles de BD separados y respaldos diarios; no hay configuración en el repo | `config/settings` y compose | Hay que verificarlo en infraestructura o corregir el README |
| D11 | `docs/adr/ADR-01` está “Propuesto” aunque sus tareas 1, 2 y 5 ya están implementadas (fórmula v2, `met_60`, pruebas); además afirma que el catálogo backend tiene 6 actividades cuando el CSV actual trae 95 | Código y CSV actuales | Estado formal y cifras del ADR desactualizados |

### 10.4 Lo que dice el grafo

**Nodos más conectados (abstracciones centrales):**

| Nodo | Aristas | Lectura |
|---|---|---|
| `Comida` | 46 | Es el agregado que une foto, items, correcciones y recomendación |
| `Usuario` | 33 | Centro de identidad, perfil, consentimientos y permisos |
| `Settings` | 31 | La configuración es un hub real: casi todo pasa por `settings.PANDA` |
| `react` / `react-router-dom` | 30 / 29 | El frontend está fuertemente acoplado a rutas y componentes |
| `App()` | 29 | Punto de entrada de la SPA |
| `create_app()` | 26 | Punto de entrada del servicio de IA |
| `ErrorPanda` | 25 | El contrato de errores atraviesa todo el backend |
| `AlimentoFuente` | 24 | La trazabilidad de la fuente nutricional es central |
| `Actividad` | 24 | El catálogo MET conecta recomendación, preferencias y API |

**Comunidades que estructuran el sistema (muestra):** `recomendacion.py`, `test_ia_endpoints.py`, `test_actividad.py`, `POST /v1/texto/estimar`, “Esquema completo de BD en Django”, `calidad-y-pruebas`, `bam.py`, `comidas/services.py`, `estimacion/services.py`, `MealDraft.jsx`, `App.jsx`, `identidad/views.py`, `resiliencia.py`, `texto/servicio.py`, `vision/router.py`, `asistente/servicio.py`, `integracion-local.yml`.

**Conexiones sorprendentes que el grafo revela:**

- Las claves de nutrientes en español del notebook conectan con la ficha del modelo (la consistencia de nombres es un requisito real, no un detalle).
- La decisión “LLM en proceso aparte” del ADR-IA-01 conecta con el endpoint de texto: la arquitectura del LLM condiciona el producto.
- El pipeline de texto (extracción → BAM/USDA → endpoint → cliente del backend → comida borrador) es una cadena completa documentada en PRs.
- El pipeline de visión (foto segura → puerto → servicio → adaptador → registro de comida) está igualmente trazado.
- “Privacidad, exportación y retención” agrupa borrado de comidas, eliminación de cuenta, exportación y jobs.

**Huecos que el grafo marca:**

- 27 nodos aislados (≤1 conexión): `panda-ia-service`, alertas Prometheus, “Desactivar en lugar de borrar en el admin”, “Pruebas IDOR”, iconos sociales, etc.
- 48 comunidades finas (<3 nodos) omitidas del reporte.
- 426 aristas inferidas (8 %) con confianza media 0.91; las de `Comida` (30) y `Usuario` (17) son las que más conviene verificar.
- La comunidad de `recomendacion.py` tiene cohesión 0.12: el grafo sugiere dividirla, pero es un módulo de dominio pequeño y bien probado; la baja cohesión refleja que mezcla datos, reglas y cálculo, no necesariamente un problema.
- No hay ciclos de importación detectados.

### 10.5 Riesgos actuales

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| El modelo no se publica y producción arranca con `falso` | Media | Alto | Publicar `best.pt` y fijar SHA en el release |
| Texto/asistente sin medir en host real | Alta | Medio | Correr `prueba_carga` y `evaluar_texto` antes de abrir |
| Dos motores de actividad dan cifras distintas | Alta | Medio | Ejecutar la opción (a) del ADR-01 |
| Contrato de visión sin aprobar | Alta | Medio | Cerrar SCRUM-768 y AD-06 |
| Documentación desactualizada confunde al equipo | Alta | Medio | Este documento + regenerar endpoints/README |
| Frontend sin tests | Alta | Medio | Al menos pruebas de humo E2E del flujo crítico |
| Sin verificación real de respaldos | Media | Alto | Probar restauración en staging |
| Datos de salud en logs por error futuro | Baja | Alto | Revisión de logging en cada PR + pruebas existentes |

---

## 11. Brechas y pendientes priorizados

### P0 — Necesario para considerar el MVP “cerrado”

| # | Pendiente | Por qué | Criterio de aceptación |
|---|---|---|---|
| P0-1 | Aprobar el contrato de visión (Opción A) y actualizar AD-06 | El código ya lo implementa; falta la decisión formal | Documento firmado/aprobado por Iván; AD-06 redactado como “el modelo estima kcal de foto; el backend recalcula al corregir” |
| P0-2 | Publicar `best.pt` en el release `modelo-v1` y fijar `IA_MODELO_SHA256` | Sin pesos, producción usa el modelo falso | Release con archivo + SHA verificado en el arranque |
| P0-3 | Ejecutar la opción (a) del ADR-01 | Hoy `/actividad/*` depende de la IA y difiere de la recomendación | Backend resuelve catálogo/cálculo con el dominio; `/v1/actividad/*` solo demo y marcado obsoleto |
| P0-4 | Actualizar `docs/ENDPOINTS_BACKEND.md` y el README | Están por detrás del código | Documentos regenerados desde `3619320e` o posterior |
| P0-5 | Corregir la recuperación de contraseña | La UI miente | Endpoint + correo o mensaje “no disponible” honesto; retirar `requestReset` fantasma |
| P0-6 | Desplegar Staging/Producción | Todo está probado solo en local/CI | Compose de producción levantado, `/health` y `/ready` verdes, smoke test |

### P1 — Calidad y coherencia

| # | Pendiente | Detalle |
|---|---|---|
| P1-1 | Cablear o eliminar el modo mock | Si se conserva, `api.js` debe consultar `VITE_USE_MOCK`; si no, borrar archivos y guía |
| P1-2 | Limpiar `frontend/src/api/` legacy | Evita dos clientes con comportamientos distintos |
| P1-3 | Completar la regresión de visión | 10 fotos + `esperado.json` + `pytest -m regresion` |
| P1-4 | Evaluar texto con Qwen y USDA | `scripts/evaluar_texto.py`, anotar MAPE |
| P1-5 | Subir `BAM.xlsx` | Sin BAM, el texto solo funciona con USDA |
| P1-6 | Medir Qwen en el host | Decidir CPU vs GPU con datos |
| P1-7 | Estadísticas por periodo (RF-08) | Agregados por día/semana, no solo listado |
| P1-8 | Enlazar `DISENO_BASE_DE_DATOS.pdf` o retirar el enlace | Documento inexistente |
| P1-9 | Verificar respaldos y roles de BD | README los afirma; el repo no los configura |
| P1-10 | Correlación de `request_id` backend↔IA | Facilita depurar fallos de IA |

### P2 — Evolución de producto

| # | Pendiente | Detalle |
|---|---|---|
| P2-1 | Desglose real por alimento | Opción B del contrato de visión (modelo multimodal o detector) |
| P2-2 | Metas de peso, gráficas, hidratación, avisos (N-08/N-09) | Requiere ampliar el esquema |
| P2-3 | Rutinas según nivel y equipo (N-07) | Catálogo y reglas nuevas |
| P2-4 | Panel de administración más allá del admin de Django (N-10/N-11) | Métricas de uso y salud del servicio |
| P2-5 | Separación real en microservicios + API Gateway | Ver §12 |
| P2-6 | MongoDB para `analisis_detalle` | Ver §12 |

---

## 12. Estado objetivo: cómo debería terminar funcionando

> Esta sección distingue **el objetivo del documento de visión** (arquitectura de microservicios) de **la evolución realista del MVP actual**. No se trata de reescribir todo: el sistema ya tiene las piezas funcionales; el objetivo es separarlas cuando el uso lo justifique y cerrar las brechas de producto.

### 12.1 Arquitectura objetivo según el documento de visión

Panda se divide en **cinco microservicios** más un **API Gateway** que centraliza las peticiones del cliente. Cada microservicio es dueño de su información y no accede directamente a la base de otro.

| Componente | Responsabilidad | Base de datos | Consume |
|---|---|---|---|
| **API Gateway** | Punto único de entrada, enrutamiento y validación del JWT | — | MS-1 a MS-5 |
| **MS-1 Usuarios y Autenticación** | Registro, login, roles (usuario/administrador) y perfil opcional | PostgreSQL | — |
| **MS-2 Análisis de Imágenes e IA** | Recibe la foto, la procesa con el modelo propio, valida el resultado y calcula calorías | MongoDB (`analisis_detalle`) | Modelo de IA, MS-3, MS-5 |
| **MS-3 Información Nutricional** | Catálogo de alimentos con valores por 100 g y por porción | PostgreSQL | — |
| **MS-4 Recomendaciones** | Calcula minutos de cada actividad para gastar las kcal estimadas | PostgreSQL | MS-1 (peso) |
| **MS-5 Historial** | Guarda el resumen de cada análisis y permite consultarlo | PostgreSQL | — |

**Bases de datos objetivo**

- **PostgreSQL:** usuarios, roles, perfiles, catálogos y resumen de cada análisis. Un *schema* por microservicio (`usuarios`, `nutricion`, `actividades`, `historial`). Las tablas `ALIMENTO` y `ACTIVIDAD_FISICA` son catálogos de su propio servicio y no se relacionan por FK con los demás.
- **MongoDB:** colección `analisis_detalle` con el documento completo de cada análisis (imagen/modelo, lista anidada de alimentos detectados, recomendaciones y salida cruda). Se enlaza con PostgreSQL por `id_analisis` e `id_usuario`. La razón: la salida del modelo es variable y evoluciona con el reentrenamiento; un documento evita migraciones y conserva la evidencia para auditar.

**Flujo objetivo de una foto**

```mermaid
flowchart LR
    C["Cliente"] --> G["API Gateway<br/>JWT"]
    G --> MS1["MS-1 Usuarios"]
    G --> MS2["MS-2 Análisis e IA"]
    G --> MS4["MS-4 Recomendaciones"]
    G --> MS5["MS-5 Historial"]
    MS2 --> M["Modelo de visión propio"]
    MS2 --> MS3["MS-3 Nutrición"]
    MS2 --> MONGO[("MongoDB<br/>analisis_detalle")]
    MS2 --> MS5
    MS4 --> MS1
    MS1 --> PG1[("PostgreSQL<br/>usuarios")]
    MS3 --> PG2[("PostgreSQL<br/>nutrición")]
    MS4 --> PG3[("PostgreSQL<br/>actividades")]
    MS5 --> PG4[("PostgreSQL<br/>historial")]
```

**Comportamiento objetivo del producto**

| Flujo | Cómo debe terminar funcionando |
|---|---|
| Registro/onboarding | Cuenta con rol, consentimientos versionados, perfil físico opcional, preferencias; el gateway valida JWT y enruta a MS-1 |
| Análisis por foto | Gateway → MS-2; MS-2 valida imagen, llama al modelo, contrasta con MS-3, guarda el documento crudo en MongoDB y el resumen en MS-5; responde con alimentos, porciones, kcal por alimento y total, confianza y avisos |
| Corrección | El usuario edita alimentos/porciones; se conserva la estimación original y se audita cada cambio; se recalcula el total y la recomendación |
| Recomendación | MS-4 calcula con `MET × peso × horas` (o fórmula neta versionada), usando el peso de MS-1 y el catálogo de MS-4; devuelve varias alternativas con duración y sesiones |
| Historial | MS-5 guarda el resumen y permite consultar por periodo; el detalle completo vive en MongoDB |
| Asistente | Servicio de IA (dentro de MS-2 o propio) responde con contexto del usuario; no persiste conversaciones |
| Administración | Gestión de usuarios, catálogos y supervisión del servicio de IA (N-10/N-11) |
| Privacidad | Acceso solo del propietario, cifrado en tránsito y reposo, borrado completo, exportación, retención de borradores |

### 12.2 Mapa del estado actual al objetivo

| Objetivo | Hoy | Qué falta para llegar |
|---|---|---|
| API Gateway | No existe; el frontend llama directo al backend | Introducir gateway (Nginx/Kong/Envoy o un BFF Django) y mover la validación JWT allí; el backend actual puede ser el “monolito” detrás |
| MS-1 Usuarios | `panda.identidad` dentro del monolito | Extraer app/servicio, schema propio, mismo contrato |
| MS-2 Análisis e IA | `panda.estimacion` + `ia-service` | Formalizar la frontera; añadir MongoDB para `analisis_detalle` |
| MS-3 Nutrición | `panda.catalogos` | Extraer catálogo y API; puede quedarse como librería compartida al inicio |
| MS-4 Recomendaciones | `panda.dominio.recomendacion` + `panda.recomendacion` | Extraer servicio o mantenerlo en el monolito con API propia; ejecutar ADR-01 |
| MS-5 Historial | `panda.comidas` | Extraer historial y resumen; mover el detalle a MongoDB |
| MongoDB `analisis_detalle` | No existe; `estimacion_original` JSON en PostgreSQL | Decidir si el JSON actual es suficiente para el MVP o si se migra a documentos |
| Modelo por alimento | Modelo de totales + ítem único | Opción B: detector/clasificador por alimento o modelo multimodal |
| Actividad única | Dos motores | ADR-01 opción (a) |

### 12.3 Qué se conserva del diseño actual (no rehacer)

- El **contrato de errores** y el formato de respuesta.
- El **dominio puro** de calorías y recomendación, con fórmulas versionadas.
- La **auditoría inmutable** (`estimacion_original` + `Correccion`).
- El **puerto de visión** y la resiliencia (reintento, presupuesto, breaker).
- La **separación de responsabilidades** por apps de Django, que ya anticipa los microservicios.
- La **seguridad de sesión** (JWT corto + refresh rotativo en cookie).
- La **privacidad por diseño** (fotos fuera de BD, sin PII en logs, consentimientos versionados).
- El **servicio de IA sin estado** y con API key servicio-servicio.

### 12.4 Contratos objetivo

**Cliente ↔ Gateway**

- `Authorization: Bearer <JWT>`; refresh en cookie HttpOnly.
- JSON camelCase, rutas sin barra final, errores `{error:{code,message,details,requestId}}`.
- Versionado en la URL (`/api/v1`).

**Gateway ↔ microservicios**

- HTTP interno con mTLS o red privada + token de servicio.
- Timeouts y reintentos idempotentes; circuit breaker por servicio.
- `X-Request-Id` propagado de extremo a extremo.
- Contratos OpenAPI por servicio, validados en CI.

**MS-2 ↔ modelo**

- `POST /v1/vision/estimar` con `X-API-Key`, multipart `foto`, límites de tamaño/resolución.
- Respuesta con nutrientes, rango ±%MAE, modelo/versión y avisos.
- Si se adopta la Opción B: lista de alimentos con nombre, gramos y confianza.

**MS-4 ↔ MS-1**

- Solo peso (y edad si se usa el factor K), nunca datos identificables.
- Caché de catálogo y cálculo determinista por versión de fórmula.

### 12.5 Requisitos no funcionales objetivo

| RNF | Objetivo medible |
|---|---|
| Rendimiento | p95 de análisis de foto ≤ 10 s en carga de 10 usuarios; p95 de texto ≤ 30 s |
| Disponibilidad | La recomendación y el historial funcionan con la IA caída; el análisis muestra error claro y permite registro manual |
| Escalabilidad | IA escalable de forma independiente (réplicas/workers); gateway sin estado; DB con réplicas de lectura si hace falta |
| Seguridad | JWT corto + refresh rotativo; TLS; secretos fuera del repo; roles de BD separados; OTP en admin; auditoría |
| Privacidad | Borrado completo, exportación, retención de borradores, sin PII en logs, fotos cifradas en reposo |
| Observabilidad | `/health`, `/ready`, métricas Prometheus, alertas, `request_id` correlacionado, trazas si el coste lo justifica |
| Mantenibilidad | Dominio framework-free, cobertura ≥ 80 % en dominio, contratos OpenAPI, ADR para decisiones |

### 12.6 Fases de evolución con criterios de aceptación

**Fase 0 · Consolidar el MVP (ahora)**

- Cerrar P0-1 a P0-6.
- Criterio: flujo completo en Staging con modelo real, documento de endpoints actualizado y decisión de visión aprobada.

**Fase 1 · Coherencia funcional**

- Ejecutar ADR-01 (actividad en backend), cablear o eliminar mock, arreglar recuperación de contraseña, estadísticas básicas.
- Criterio: una sola cifra de actividad en toda la app; sin rutas fantasma; RF-08 con agregados por día/semana.

**Fase 2 · Endurecer operación**

- Respaldos verificados, roles de BD, despliegue reproducible, medición de Qwen, regresión de modelo, alertas probadas.
- Criterio: restauración de respaldo documentada; p95 medidos; runbook de incidentes.

**Fase 3 · Extraer servicios**

- Separar MS-1, MS-3, MS-4 y MS-5 del monolito, empezando por el que más duela operativamente (probablemente MS-2/IA).
- Introducir gateway.
- Criterio: cada servicio con su BD/schema, contrato OpenAPI y despliegue independiente; el flujo completo sigue pasando las pruebas de contrato.

**Fase 4 · Detalle de análisis en MongoDB**

- Migrar `analisis_detalle` a documentos; conservar el resumen relacional.
- Criterio: un documento por análisis con salida cruda, alimentos y recomendaciones; consultas de historial siguen rápidas.

**Fase 5 · Producto ampliado**

- Metas de peso, gráficas, hidratación, avisos, rutinas por nivel/equipo, panel de administración.
- Criterio: N-07 a N-11 cubiertas con pruebas y consentimientos actualizados.

---

## 13. Decisiones abiertas (ADR pendientes)

| Decisión | Documento | Estado | Qué falta |
|---|---|---|---|
| Contrato de visión: Opción A (totales) vs Opción B (lista de alimentos) | `ia-service/docs/contrato-vision.md` | A implementada, sin aprobación | Confirmar nombre del ítem, quién calcula el rango y nueva redacción de AD-06 |
| Fuente única de actividad | `docs/adr/ADR-01-fuente-actividad.md` | Propuesto | Aprobar; ejecutar tarea 3 (backend sin IA) y marcar `/v1/actividad/*` obsoleto |
| Host del servicio de IA: CPU vs GPU | `ia-service/docs/adr/ADR-IA-01-host-del-servicio.md` | Propuesto | Medir Qwen en el host real y decidir |
| ¿Se migra el detalle a MongoDB? | Visión del proyecto | No decidido | Evaluar volumen y variabilidad; el JSON actual puede bastar para el MVP |
| ¿Gateway propio o monolito modular? | Visión del proyecto | No decidido | Empezar por monolito modular es razonable; el gateway se justifica al extraer servicios |

---

## 14. Cómo mantener este documento

1. **Actualizar el grafo** después de cambios grandes:

   ```bash
   graphify update .
   ```

   El grafo actual se construyó desde `3619320e` en la rama `feat/catalogos-fdc-y-met-compendio`; si cambias de rama o `git rev-parse HEAD` cambia, el reporte puede quedar desfasado. Regenerarlo sobre la rama integrada antes de citarlo.

2. **Regenerar el contrato OpenAPI** cuando cambien rutas o serializers:

   ```bash
   cd backend
   python manage.py spectacular --file openapi.yaml --validate
   ```

3. **Regenerar `docs/ENDPOINTS_BACKEND.md`** a mano o con el script que corresponda; hoy está desactualizado.

4. **Actualizar el README** cuando se cierre un bloque del roadmap (onboarding, foto, recomendación, historial, asistente ya están hechos).

5. **Registrar cada decisión arquitectónica** como ADR en `docs/adr/` (backend) o `ia-service/docs/adr/` (IA), con estado, contexto, opciones, decisión y consecuencias.

6. **No duplicar la verdad:** este documento explica el “por qué” y el estado; el contrato formal es `openapi.yaml`; los detalles de operación están en `docs/GUIA_LEVANTAMIENTO.md`.

---

## 15. Apéndices

### A. Glosario

| Término | Significado |
|---|---|
| **BAM** | Base de Alimentos Mexicanos; tabla de composición usada para texto |
| **USDA FDC** | FoodData Central del USDA; respaldo cuando BAM no tiene el alimento |
| **MET** | Equivalente metabólico; energía de una actividad respecto al reposo |
| **met-neto-v2** | Fórmula de actividad con `(MET − 1)` y factor K por edad |
| **%MAE** | Error absoluto medio porcentual; se usa para el rango del modelo |
| **RD-01/RD-05/RD-06/RD-07** | Reglas de dominio: perfil/consentimientos, una recomendación vigente, no dejar comida sin items, TTL de borradores |
| **RN-01 a RN-04** | Reglas de seguridad de recomendación: intensidad, límites, sesiones, mensaje neutral |
| **PF-02** | Problema de contrato frontend↔backend documentado en `ENDPOINTS_BACKEND.md` |
| **UUID** | Identificador no enumerable usado en la API |
| **R2** | Cloudflare R2; almacenamiento de fotos |
| **OTP/TOTP** | Segundo factor para el admin en producción |
| **Breaker** | Cortacircuitos que deja de llamar a la IA tras fallos repetidos |

### B. Variables de entorno principales

| Variable | Uso | Default |
|---|---|---|
| `DJANGO_SECRET_KEY` | Firma de Django | Obligatoria |
| `JWT_SIGNING_KEY` | Firma de JWT | `SECRET_KEY` |
| `DATABASE_URL` | PostgreSQL | Obligatoria |
| `ALLOWED_HOSTS` | Hosts permitidos | `localhost,...` en dev |
| `CORS_ALLOWED_ORIGINS` | Origen del frontend | `http://localhost:5173` |
| `AUTH_COOKIE_SECURE` | Cookie segura | `true` (dev la apaga) |
| `STORAGE_BACKEND` | `local`/`r2`/`memory` | `local` |
| `R2_*` | Credenciales y bucket | — |
| `VISION_PROVIDER` | `fake`/`ia_propia`/ruta | `fake` |
| `IA_SERVICE_URL` | URL interna de la IA | `http://ia:8000` |
| `VISION_API_KEY` / `PANDA_IA_API_KEY` | Clave servicio-servicio | Obligatoria |
| `IA_API_KEYS` | Claves aceptadas por la IA | — |
| `IA_MODELO` | `siglip`/`falso` | `siglip` (dev: `falso`) |
| `IA_MODELO_URL` / `IA_MODELO_SHA256` | Pesos y verificación | — |
| `IA_LLM` | `falso`/`openai`/`transformers` | `falso` |
| `IA_LLM_URL` / `IA_LLM_MODELO` | Ollama/vLLM y modelo | `http://localhost:11434/v1`, Qwen3-4B |
| `IA_BAM_PATH` | Excel/CSV de BAM | `/datos/BAM.xlsx` |
| `IA_USDA_API_KEY` | Clave USDA | — |
| `VITE_API_URL` | Base de la API para el frontend | `http://localhost:8000/api/v1` |
| `VITE_USE_MOCK` | Modo mock | `false` (no cableado) |
| `CONSENT_*` | Versiones de avisos | `2026-10` |
| `LIMITE_DIARIO_ESTIMACIONES` | Tope de fotos/día | `30` |

### C. Archivos clave para orientarse rápido

| Quiero entender… | Leo… |
|---|---|
| El flujo completo de una comida | `backend/panda/comidas/services.py` + `views.py` |
| Las fórmulas | `backend/panda/dominio/calorias.py` + `recomendacion.py` |
| El contrato de visión | `backend/panda/estimacion/puertos.py`, `adaptadores/ia_propia.py`, `ia-service/docs/contrato-vision.md` |
| El modelo | `ia-service/modelo/FICHA_MODELO.md`, `app/vision/estimador.py`, `app/vision/pesos.py` |
| La seguridad | `backend/config/settings/base.py`, `panda/identidad/*`, `panda/comun/errores.py`, `ia-service/app/seguridad.py` |
| La infraestructura | `docker-compose.yml`, `docs/GUIA_LEVANTAMIENTO.md`, `.github/workflows/*` |
| El frontend | `frontend/src/App.jsx`, `lib/api.js`, `lib/mealsApi.js`, `context/MealDraft.jsx` |
| El estado del proyecto | `docs/pr/SCRUM-*.md` y este documento |

### D. Rutas del frontend vs backend (verificación rápida)

| El frontend llama a | Backend actual | Estado |
|---|---|---|
| `POST /auth/login`, `/auth/registro`, `/auth/refresh`, `/auth/logout` | Igual | ✅ |
| `GET/PATCH /usuarios/me`, `DELETE /usuarios/me` | Igual | ✅ |
| `GET/PUT /perfil`, `GET/PUT /perfil/preferencias-actividad` | Igual | ✅ |
| `GET/POST /consentimientos` | Igual | ✅ |
| `GET /alimentos?q=` | Igual | ✅ |
| `GET /actividades` | Igual | ✅ |
| `POST /estimaciones` (foto) | Igual | ✅ |
| `GET/POST/DELETE /comidas` | Igual | ✅ |
| `GET/PATCH/DELETE /comidas/{id}` | Igual | ✅ |
| `GET/DELETE /comidas/{id}/foto` | Igual | ✅ |
| `POST/PATCH/DELETE /comidas/{id}/items...` | Igual | ✅ |
| `GET /comidas/{id}/correcciones` | Igual | ✅ |
| `POST /comidas/texto` | Igual | ✅ |
| `POST /asistente` | Igual | ✅ |
| `api.requestReset()` | No existe | ⛔ |

### E. Estadísticas del grafo (2026-12-09)

- 2 514 nodos, 5 235 aristas, 154 comunidades (106 mostradas, 48 finas omitidas).
- 92 % relaciones extraídas, 8 % inferidas (426 aristas, confianza media 0.91), 0 % ambiguas.
- Sin ciclos de importación.
- 27 nodos aislados; 48 comunidades de menos de 3 nodos.
- Construido desde `3619320e`, en la rama `feat/catalogos-fdc-y-met-compendio`. Al escribir, `HEAD` es `9292321` en la rama `fix/ia-asistente-llm` y las ramas divergen en 2 commits cada una: el grafo describe la rama de catálogos. Antes de usarlo para tomar decisiones sobre el `HEAD` actual, conviene regenerarlo con `graphify update .` sobre la rama integrada.

### F. Referencias

- `README.md` — visión de producto, arquitectura, ER, roadmap.
- `docs/VISION_DE_PROYECTO.pdf` — documento de visión y arquitectura objetivo.
- `docs/ENDPOINTS_BACKEND.md` — contrato humano (desactualizado; usar con cautela).
- `docs/GUIA_LEVANTAMIENTO.md` — cómo levantar y probar el monorepo.
- `ia-service/README.md` — rutas, variables, estructura y pendientes de la IA.
- `ia-service/docs/contrato-vision.md` — decisión del contrato de visión.
- `ia-service/modelo/FICHA_MODELO.md` — arquitectura, métricas y limitaciones del modelo.
- `ia-service/docs/adr/ADR-IA-01-host-del-servicio.md` — decisión de host CPU/GPU.
- `docs/adr/ADR-01-fuente-actividad.md` — fuente única de la fórmula de actividad.
- `docs/pr/` — bitácora de incrementos por historia.
- `graphify-out/GRAPH_REPORT.md` y `graphify-out/graph.json` — grafo y reporte estructural.

---

**Fin del documento.** Si algo de aquí contradice al código, gana el código: actualiza este archivo y, si el cambio es estructural, regenera el grafo.
