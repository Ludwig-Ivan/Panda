# Guía de levantamiento del monorepo (desde 0)

Guía práctica para levantar Panda en local y verificar que cada parte funciona. Está basada en la configuración real del repo (`docker-compose.yml` raíz, CI y READMEs de cada servicio).

## 1) Prerrequisitos

- Git
- Docker Desktop / Docker Engine con Docker Compose v2 (`docker compose ...`)
- (Opcional, para correr frontend fuera de Docker) Node.js 22+
- (Opcional, para correr backend/IA fuera de Docker) Python 3.12

Puertos usados por defecto:

- `5173`: frontend web (perfil `web` o contenedor `frontend`)
- `8000`: backend API (`api`)
- `8100`: servicio de IA (`ia`) en el host
- `5432`: PostgreSQL (`db`)

## 2) Clonar y preparar variables de entorno

```bash
git clone -b develop https://github.com/Ludwig-Ivan/Panda.git
cd Panda

cp .env.example .env
```

Genera la API key compartida entre backend e IA (el compose raíz la exige):

```bash
# Linux/macOS (Git Bash también funciona)
sed -i "s/^PANDA_IA_API_KEY=.*/PANDA_IA_API_KEY=$(openssl rand -hex 24)/" .env
```

En Linux, descomenta/agrega tu UID para evitar problemas de permisos con archivos montados (`media/`, etc.):

```bash
echo "UID=$(id -u)" >> .env
```

> Nota: `.env.example` de la raíz es la **única plantilla** del monorepo. Docker Compose, backend, IA y frontend (Vite) leen este `.env` centralizado. `backend/.env` e `ia-service/.env` solo se soportan como compatibilidad legacy local (si existen).

## 3) Levantar el monorepo completo (recomendado)

Desde la raíz del repo:

```bash
docker compose up -d --build
```

Esto levanta:

- `db` (PostgreSQL 16)
- `ia` (FastAPI, modelo `falso` por defecto)
- `api` (Django + DRF)

Al iniciar, `api` ejecuta automáticamente:

- `python manage.py migrate --noinput`
- `python manage.py cargar_catalogos`
- `python manage.py crear_usuario_demo`
- `python manage.py runserver 0.0.0.0:8000`

### Ver estado

```bash
docker compose ps
docker compose logs -f api
docker compose logs -f ia
```

### URLs útiles

- Backend health: `http://localhost:8000/health`
- API base: `http://localhost:8000/api/v1`
- OpenAPI/Docs (solo con `DEBUG`/staging según settings): `http://localhost:8000/api/docs`
- IA health: `http://localhost:8100/health`
- IA ready: `http://localhost:8100/ready`
- IA demo (si `IA_DEMO=true`, en local sí): `http://localhost:8100/demo`

## 4) Levantar frontend

### Opción A: perfil `web` del compose raíz (Node dev server)

```bash
docker compose --profile web up -d
```

- Frontend: `http://localhost:5173`
- Usa `VITE_API_URL=http://localhost:8000/api/v1` (definido en compose)

### Opción B: frontend local (Vite)

```bash
cd frontend
npm install
npm run dev
```

Notas:

- Vite lee las variables `VITE_*` desde el `.env` de la **raíz** (configurado en `frontend/vite.config.js` con `envDir: '..'`).
- `VITE_USE_MOCK=true`: permite probar pantallas sin backend.
- Para usar backend real, pon `VITE_USE_MOCK=false` y ajusta `VITE_API_URL` (normalmente `http://localhost:8000/api/v1`).

## 5) Cómo probar que todo funciona

### 5.1 Prueba rápida (smoke) del stack local

Con `db` + `ia` levantados (y API disponible), ejecuta:

```bash
docker compose up -d api
python scripts/humo_local.py
```

`scripts/humo_local.py` valida el flujo base contra la API local.

### 5.2 Probar backend (dentro de Docker, rápido)

Con el stack levantado:

```bash
docker compose exec api pytest
```

> `backend/pyproject.toml` configura pytest con `--ds=config.settings.test` por defecto.

### 5.3 Probar servicio de IA (como en CI/local por perfil test)

```bash
docker compose --profile test run --rm ia-pruebas
```

Este comando ejecuta dentro del contenedor:

- `ruff check --no-cache .`
- `ruff format --check --no-cache .`
- `pytest -q -p no:cacheprovider -m 'not regresion'`

### 5.4 Probar integración backend ↔ IA (contrato)

```bash
docker compose --profile test run --rm integracion
```

Requisitos:

- `db` saludable
- `ia` saludable
- `PANDA_IA_API_KEY` configurada en `.env`

Ejecuta `pytest -q -m integracion` en backend contra la IA real del compose.

### 5.5 Verificación completa de backend (estilo CI)

CI corre en `backend/` con Postgres y estas variables (ejemplo):

- `DJANGO_SETTINGS_MODULE=config.settings.test`
- `DATABASE_URL=postgres://panda:panda@localhost:5432/panda_test`
- `STORAGE_BACKEND=memory`

Comandos (desde `backend/`):

```bash
ruff check . && ruff format --check .
mypy panda config
lint-imports
python manage.py makemigrations --check --dry-run
pytest --cov=panda --cov-report=term-missing
coverage report --include="panda/dominio/*" --fail-under=80
```

Nota: en local necesitas un Postgres accesible y dependencias instaladas (`pip install -r requirements/dev.txt`). Si no quieres montar eso en tu máquina, usa el flujo con Docker.

### 5.6 Verificación de IA service (local, fuera de Docker)

Desde `ia-service/`:

```bash
python -m venv .venv
# activar venv según tu shell
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchvision==0.29.2
pip install -r requirements/dev.txt

ruff check . && ruff format --check .
pytest -q -m "not regresion"
```

Para correr con modelo falso:

```bash
cp .env.example .env   # IA_MODELO=falso
uvicorn app.main:create_app --factory --reload --port 8100
```

### 5.7 Frontend (verificación manual/build)

```bash
cd frontend
npm run build
npm run preview
```

No hay scripts de lint/test configurados en frontend actualmente.

## 6) Perfiles y variantes útiles

- Levantar frontend con compose: `docker compose --profile web up -d`
- Levantar Ollama (LLM): `docker compose --profile llm up -d`
- Pruebas IA (perfil test): `docker compose --profile test run --rm ia-pruebas`
- Integración backend↔IA (perfil test): `docker compose --profile test run --rm integracion`
- GPU (IA): `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d`

## 7) Comandos útiles de operación

```bash
# Ver logs
docker compose logs -f api
docker compose logs -f ia

# Reiniciar un servicio
docker compose restart api

# Ejecutar migraciones manualmente
docker compose exec api python manage.py migrate

# Crear superusuario (si lo necesitas)
docker compose exec api python manage.py createsuperuser

# Apagar todo
docker compose down

# Apagar y borrar volúmenes (reset completo de BD/modelos)
docker compose down -v
```

## 8) Problemas comunes

- **Falta `PANDA_IA_API_KEY`**: el compose raíz la marca como requerida. Cópiala desde `.env.example` y genera un valor.
- **Permisos en Linux al escribir `media/`**: agrega `UID=$(id -u)` al `.env`.
- **Puertos ocupados** (`8000`, `8100`, `5173`, `5432`): libera el puerto o ajusta el mapeo en compose.
- **IA tarda en estar “ready”**: la primera vez puede descargar/verificar modelo/cache; revisa `docker compose logs -f ia`.
- **Frontend no conecta al backend**: confirma `VITE_API_URL` (debe incluir `/api/v1` para Vite dev; `/api` para el servicio Nginx `frontend`) y que `VITE_USE_MOCK=false` cuando quieras usar API real. Revisa el `.env` de la raíz.
- **Cambios de API**: si modificas endpoints/serializers, actualiza `backend/openapi.yaml` (CI lo valida cuando `VALIDAR_OPENAPI=true`).

## 9) Referencias rápidas del repo

- `README.md` (arranque rápido)
- `docker-compose.yml` (stack local completo)
- `.github/workflows/backend-ci.yml` (checks backend)
- `.github/workflows/ia-ci.yml` (checks IA)
- `.github/workflows/integracion-local.yml` (integración por compose)
- `backend/pyproject.toml` (pytest/ruff/mypy)
- `ia-service/README.md` (detalle del servicio de IA)
