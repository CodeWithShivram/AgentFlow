# Developer Guide

*For engineers working on AgentFlow itself. The binding engineering rules are in `CLAUDE.md` at the repository root; architecture decisions are in `docs/ADR/`.*

## 1. Prerequisites

| Software | Version | Purpose |
|---|---|---|
| uv | 0.12+ | Python 3.12 toolchain and dependency manager (`uv python install 3.12`) |
| Node.js / npm | 24 / 11 | Frontend (`npm ci`; exact versions saved via `frontend/.npmrc`) |
| Docker Desktop / Engine | 29+ | PostgreSQL 18.6, Redis 8.10.3, sandbox images, previews |
| PowerShell | 5.1+ | Developer scripts (Windows); on Linux run the equivalent commands shown below |

## 2. Repository structure

```
backend/
  app/            api/v1 · services · repositories · models · schemas · workflows · planning
                  agents · execution · verification · projects · sandbox · llm · orchestration
                  worker · core · db · artifacts · tools
  alembic/        45 migrations (0001…0045)
  tests/          unit/ (no services needed) · integration/ (PostgreSQL, Redis, Docker)
frontend/
  app/            Next.js App Router routes (24 pages)
  features/       feature modules (projects, workflows, agents, workspace, analytics…)
  lib/api/        typed API client, endpoints, types, errors
  components/     ui/ (Radix-based) · common/
infrastructure/   docker/ (Compose) · sandbox/ (5 image Dockerfiles)
scripts/          dev.ps1 · check.ps1 · quick.ps1 · infra.ps1 · sandbox.ps1 · live-smoke.ps1
docs/ADR/         83 architecture decision records
```

## 3. Installation and environment

```powershell
Copy-Item .env.example .env      # replace every change-me; see comments in the file
cd backend;  uv sync;  cd ..
cd frontend; npm ci;   cd ..
powershell -ExecutionPolicy Bypass -File scripts/sandbox.ps1 build
```

Every setting comes from `backend/app/core/config.py` (`Settings`); code never reads `os.environ` directly. Important groups:

| Variables | Meaning |
|---|---|
| `POSTGRES_*`, `API_DB_PASSWORD`, `WORKER_DB_PASSWORD` | Admin (migrations only) and the restricted API and worker roles |
| `REDIS_*` | Broker and rate limits |
| `AUTH_JWT_SIGNING_KEYS`, `AUTH_JWT_ACTIVE_KEY_ID`, `AUTH_COOKIE_SECURE` | Sessions (keys of 32+ characters) |
| `MODEL_PROVIDER`, `MODEL_NAME`, `MODEL_API_KEY`, `MODEL_FALLBACK_NAME`, `MODEL_JOB_MODELS` | Platform model access |
| `MODEL_KEYS_MASTER_KEY` | Encrypts workspace model keys (keep it stable) |
| `ARTIFACT_STORAGE_ROOT`, `PROJECT_WORKSPACE_ROOT` | Absolute paths outside the repository |
| `CORS_ALLOWED_ORIGINS` | Browser origins allowed to call the API |

## 4. Database setup

```powershell
powershell -ExecutionPolicy Bypass -File scripts/infra.ps1 up         # PostgreSQL + Redis
cd backend
uv run alembic upgrade head
uv run python -m app.db.roles provision    # API and worker roles + grants (after every migration)
uv run python -m app.agents.seed           # built-in agents
uv run python -m app.llm.pricing load      # price snapshots from app/llm/pricing.json
```

`scripts/dev.ps1 up` does all of this for you.

## 5. Local development

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 up       # API :8010, web :3000, worker, Beat
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 logs
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 restart  # after backend changes (worker code)
```

Running pieces individually:

```powershell
cd backend; uv run uvicorn app.main:create_app --factory --reload --port 8010 --loop asyncio:SelectorEventLoop
cd backend; uv run celery -A app.worker.celery_app worker --pool=solo -Q execution,maintenance --loglevel=INFO
cd backend; uv run celery -A app.worker.celery_app beat --loglevel=INFO
cd frontend; npm run dev
```

On Windows, `--loop asyncio:SelectorEventLoop` is required (async psycopg; ADR-0005). There is no module-level `app`; use the factory.

## 6. Build

- **Frontend:** `cd frontend; npm run build` (production build; `next start` serves it).
- **Backend:** no build step (the uv-managed virtual environment).
- **Sandbox images:** `scripts/sandbox.ps1 build`.

## 7. Quality gates

| Command | What it runs |
|---|---|
| `scripts/quick.ps1 [-Tests]` | Changed files: ruff, mypy, eslint, typecheck, related tests (`-Tests` adds backend unit tests, about 40 s) |
| `scripts/check.ps1` | Everything: ruff format/check, mypy, alembic check, pytest -n 4, eslint, tsc, vitest, next build |
| Backend only | `uv run ruff format --check . ; uv run ruff check . ; uv run mypy app tests alembic ; uv run alembic check ; uv run pytest -n 4` |
| Frontend only | `npm run lint ; npm run typecheck ; npm test ; npm run build` |

Integration tests need `scripts/infra.ps1 up`. Docker-based tests carry `@pytest.mark.sandbox` and are skipped when an image is missing.

## 8. Debugging

- **Logs:** JSON with `request_id` (also in the `X-Request-ID` response header) and redacted secrets. `scripts/dev.ps1 logs` tails all processes.
- **Readiness:** `GET /api/v1/health/ready` (database, Redis, relay heartbeat).
- **Interactive API docs:** http://localhost:8010/docs (non-production).
- **Stuck work:** the project's attention reasons, `outbox_events` (status, attempts, error type) and `workflow_events`.

## 9. Troubleshooting

See `../11_User_Documentation/TROUBLESHOOTING.md`. Developer-specific issues:
- **Shared-state test failures:** a second pytest session on the same database corrupts the test roles. Run one session at a time.
- **A worker running old code takes jobs:** `dev.ps1 up` refuses while other AgentFlow processes run.
- **Heredoc and escape problems** when editing files from shell scripts: use an editor.

## 10. Development conventions (summary of `CLAUDE.md`)

- **Commits:** one numbered step per commit (Conventional Commits). Update `progress.md`, `IMPLEMENTATION_PLAN.md` and an ADR with every step.
- **Layers:** routes validate and call services; services own rules and transactions; repositories own queries.
- **Status changes** go only through the workflow engine, under the row lock, with an event.
- **Schema changes** go only through reviewed Alembic migrations, with RLS policies for workspace tables and worker grants in `roles.py`.
- **Background work** is dispatched only through the outbox; consumers must be idempotent.
- **Model calls** go only through the gateway; tests use the mock adapter, never a real key.
- **Errors** subclass `AppError`; never return exception text; never log secrets, prompts or model output.
- **Tests:** never weaken them to make them pass; never claim a check passed without running it.
