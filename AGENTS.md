# AGENTS.md

## Repo layout (real entrypoints)
- Monorepo: `backend/` (Django 5.2 + DRF, Postgres), `frontend/` (React + Vite), `ia-service/` (FastAPI), `docs/`.
- Root `docker-compose.yml` is the main local integration stack (`db`, `api`, `ia`; profiles: `web`, `llm`, `test`). `backend/docker-compose.yml` and `ia-service/docker-compose.yml` are service-local only.
- Backend apps live under `backend/panda/` (`comun`, `identidad`, `catalogos`, `comidas`, `estimacion`, `recomendacion`, `dominio`). API routes are mounted in `backend/config/urls.py` under `/api/v1/` (currently includes identidad/catalogos/estimacion/comidas; `recomendacion` exists but is not wired there).

## Setup / run
- Copy `.env.example` -> `.env` and set `PANDA_IA_API_KEY` (root compose fails without it). On Linux also add `UID=$(id -u)` so mounted files are writable.
- Full local stack: `docker compose up -d --build` (api runs migrations, `cargar_catalogos`, `crear_usuario_demo`, then `runserver`).
- Frontend dev (standalone): `cd frontend && npm install && npm run dev`. `VITE_USE_MOCK=true` works without backend; real API needs `VITE_API_URL` pointing at the API base (compose uses `http://localhost:8000/api/v1`).

## Verification commands (use these, not guesses)
- Root compose checks: `docker compose exec api pytest`; `docker compose --profile test run --rm ia-pruebas`; `docker compose --profile test run --rm integracion` (backend↔IA contract; needs `db`+`ia` healthy). Smoke: `python scripts/humo_local.py`.
- Backend (from `backend/`, matches CI): `ruff check . && ruff format --check .` -> `mypy panda config` -> `lint-imports` -> `python manage.py makemigrations --check --dry-run` -> `pytest --cov=panda --cov-report=term-missing`. CI also enforces `coverage report --include="panda/dominio/*" --fail-under=80`.
- Backend CI/test env: `DJANGO_SETTINGS_MODULE=config.settings.test`, Postgres (`DATABASE_URL`), `STORAGE_BACKEND=memory`. `config.settings.test` forces memory storage, locmem cache, MD5 passwords, and fake vision provider.
- IA service (from `ia-service/`): install torch CPU wheel first, then `pip install -r requirements/dev.txt`; run `ruff check . && ruff format --check .` and `pytest -q -m "not regresion"` (`regresion` needs real model/assets).
- Frontend has only `npm run dev|build|preview` (no lint/test scripts).

## Conventions / gotchas
- Django settings split: `config.settings.{base,dev,test,prod}`. Business/security params live in `settings.PANDA` (not hardcoded in logic). API uses no trailing slash (`APPEND_SLASH=False`).
- `panda.dominio` must stay framework-free (enforced by `backend/.importlinter`); do not add Django/DRF/storage/other-app imports there.
- Keep logs free of personal data; photos are stored outside DB (R2/local/memory backend), IDs exposed as UUID, estimations/recommendations keep audit/versioning behavior.
- If API changes, update/regenerate `backend/openapi.yaml` (CI validates with `python manage.py spectacular --file /tmp/openapi.yaml --validate --fail-on-warn` and diffs when `VALIDAR_OPENAPI=true`).
- Pre-commit is only backend `ruff`/`ruff-format` + `gitleaks` (`.pre-commit-config.yaml`); it does not cover `ia-service`.
- PRs to `main` only from `develop` or `hotfix/*` (`.github/workflows/rama-origen.yml`). PR template expects title `tipo(alcance): SCRUM-<n> ...` and a PR doc in `docs/pr/SCRUM-<n>-<descripcion>.md` using `docs/pr/_plantilla.md` (note: template text mentions `docs/prs/`, but the actual folder is `docs/pr/`).
