# AgentFlow — Project Discovery

*Generated 2026-11-29 from the repository at commit `2846b4e` (branch `main`). Every statement below was checked against the code, migrations, tests, ADRs or Git history; nothing is inferred from intent alone.*

## 1. Project overview

AgentFlow is a self-hosted, multi-agent AI orchestration platform. A person describes work in natural language. AgentFlow analyses the request, plans it as a dependency graph of tasks, and assigns each task to a specialised AI agent. It runs the tasks in the background under limits and verifies every result with platform-owned checks, not by trusting the agent. Finally it reports progress, usage and cost.

Its main use case, added in Phase 9, is **software project generation**. One prompt becomes a planned, built, sandbox-tested and packaged software project, downloadable as a ZIP. Three stacks are supported:

- a Python CLI or API;
- a FastAPI web app with an HTML frontend;
- a React website.

| Fact | Value | Source |
|---|---|---|
| Commits | 97 (2026-11-07 → 2026-11-29) | `git log` |
| Implementation steps completed | 85 numbered steps; Phases 1–7 and 9 complete, 8.1–8.2 complete | `IMPLEMENTATION_PLAN.md` |
| Architecture decision records | 83 (`docs/ADR/`) | repository |
| Backend source / tests | ≈28.5k / ≈23.7k lines of Python | `wc -l` |
| Frontend source (app, features, lib, components) | ≈22.8k lines of TypeScript/TSX | `wc -l` |
| HTTP API | 81 paths, 97 operations | FastAPI OpenAPI schema |
| Database | 37 tables, 45 Alembic migrations | SQLAlchemy metadata, `alembic/versions` |
| Web pages | 24 Next.js routes | `frontend/app/**/page.tsx` |

## 2. Repository analysis

- **Git:** single branch `main`, tracking `origin/main` (GitHub). The working tree was clean at the start of this task.
- **Layout:**

| Path | Contents |
|---|---|
| `backend/` | FastAPI API + Celery worker (Python 3.12, uv). `app/` (code), `tests/` (unit + integration), `alembic/` (migrations) |
| `frontend/` | Next.js 16 App Router UI (React 19, TypeScript strict, Tailwind, TanStack Query, Vitest) |
| `infrastructure/docker/` | Docker Compose for PostgreSQL 18 and Redis 8 (bound to 127.0.0.1) |
| `infrastructure/sandbox/` | Dockerfiles of the 5 code-execution sandbox images |
| `scripts/` | PowerShell developer scripts (`dev.ps1`, `check.ps1`, `quick.ps1`, `infra.ps1`, `sandbox.ps1`, `live-smoke.ps1`) |
| `docs/` | 83 ADRs, `TESTING.md`, the delivery playbook |
| `.github/workflows/` | `backend-ci.yml`, `frontend-ci.yml` |
| Root | `README.md`, `CHANGELOG.md`, `CLAUDE.md` (engineering rules), `progress.md` (step log), `IMPLEMENTATION_PLAN.md`, `AGENTFLOW_HANDOFF.txt` (original specification) |

## 3. Architecture summary

A **modular monolith** with three process types sharing one codebase:

1. **API** (`app.main:create_app`, uvicorn): async FastAPI, async SQLAlchemy + psycopg 3. It validates HTTP and calls services. It never calls the message broker or an AI model directly. Its one background loop (the server-side "Build it for me" autopilot) only takes database steps through existing services.
2. **Worker** (Celery, Redis broker): runs every slow or risky job, including outbox relay, prompt analysis, planning, agent execution, verification, applying files, sandbox checks, packaging, previews, purges and key tests. It uses a sync SQLAlchemy engine as a restricted database role.
3. **Beat** (Celery scheduler): the outbox relay, the recovery sweep (every 60 s), expired-preview stops (every 60 s) and the hourly clean-up.

**PostgreSQL** is the single source of truth. Row-level security scopes every tenant query to the user's workspaces. **Redis** is transport only (broker, rate limits, heartbeats). Work is dispatched through a **transactional outbox**: rows are written in the same transaction as the state change and relayed to Celery, and consumers are idempotent through an inbox table. **Generated code** runs only in throwaway Docker containers with no network, a read-only root, no capabilities, a non-root user and resource limits.

## 4. Technology stack

| Layer | Technology (version from lockfiles) |
|---|---|
| Backend language | Python 3.12 (uv-managed) |
| API | FastAPI 0.162+, Pydantic 2, pydantic-settings, uvicorn |
| Persistence | PostgreSQL 18.6 (Docker), SQLAlchemy 2.1 (async + sync), psycopg 3.3, Alembic 1.20 |
| Background jobs | Celery 5.7 + Redis 8.10 (broker), transactional outbox/inbox |
| Orchestration | LangGraph 1.2 with Postgres checkpoints (orchestration decisions only) |
| AI models | LiteLLM 1.109 (Gemini, Anthropic, OpenAI…), deterministic mock provider for tests |
| Security | Argon2id passwords, JWT (PyJWT) in HttpOnly cookies, CSRF double-submit, AES-256-GCM (`cryptography`) for stored model keys, PostgreSQL RLS |
| Frontend | Next.js 16.4 (App Router), React 19.3, TypeScript strict, Tailwind CSS 4, Radix UI, TanStack Query 5, react-hook-form + zod, sonner |
| Code sandbox | Docker images: `python-3.12`, `python-3.12-web` (Playwright + Chromium), `node-24-typescript`, `node-24-react` (Vite, React, Vitest) |
| Quality | ruff, mypy (strict), pytest + pytest-xdist, Vitest + Testing Library, ESLint, `alembic check` |
| CI | GitHub Actions (backend: services + sandbox images; frontend: lint, typecheck, test, build) |

## 5. Implemented functionality (verified in code and tests)

- **Accounts and tenancy:** registration and login (Argon2id), cookie-only JWT sessions with refresh rotation and revocation, CSRF protection, rate limits. Workspaces have roles (OWNER, ADMIN, MEMBER, VIEWER), invitations, and PostgreSQL row-level security on every workspace table.
- **Agent registry:** versioned, immutable agent configurations; a curated tool catalog; seven built-in agents (Researcher, Analyst, Writer, Developer, Frontend Developer, QA, General); agent proposals approved by admins.
- **Workflows:** the request is analysed (clarifying questions), then planned as a versioned plan draft with schema and DAG validation, then confirmed into tasks. The state machine has an actor per edge. Approval policies, pauses, deadlines and budgets apply.
- **Execution:** a dependency-aware scheduler with parallel limits; agent attempts under guards; a tool gateway with audit rows; automatic bounded rework and reassignment; escalation to people.
- **Verification:** versioned deterministic checks plus an independent semantic evaluation by a model. Only the platform marks a task COMPLETED (also enforced by a database trigger).
- **Human intervention:** clarifications, approvals with an audit trail (`approval_decisions`), expiry, rejection notes.
- **Observability and cost:** a usage row per model call; immutable price snapshots; costs labelled actual, estimated or mock; budgets; analytics; latency and failure metrics; the timeline; an execution report; and a task graph view.
- **Software projects** (Phase 9):
  - **Stacks:** curated profiles with starter files.
  - **Workspaces:** per-project Git workspaces written only by the platform.
  - **Checks and fixes:** a sandboxed integration gate (compile/typecheck, tests, build, static web checks, a headless-browser check with planned user flows and screenshots), plus bounded automatic fix rounds, joint fixes for code and its tests, and re-checks.
  - **Packaging:** VERIFIED/PARTIAL ZIPs with a secret scan, manifest, build report and run guide.
  - **Change requests:** new versions of a completed project, with a change list.
  - **Live preview:** the app runs on an internal Docker network behind a localhost-only gateway, with a 15-minute expiry.
  - **Build it for me:** a server-side autopilot.
  - **Attention reasons and stall detection:** why a project needs a person.
  - **Build-quality panel:** first-time pass rate and fix rounds.
- **Model providers:**
  - Per-workspace model keys, encrypted with AES-256-GCM, never returned.
  - Ordered failover with rest periods: rate limited, out of credit, rejected, model unavailable.
  - Each call records the key that served it.
  - A model can be chosen per job (planning, building, fixing, reviewing).
  - Retry and fallback for transient provider errors.

## 6. Partially implemented functionality

| Area | What exists | What is missing |
|---|---|---|
| Live preview | Works on the AgentFlow host (`http://127.0.0.1:<port>`) | Remote access needs a reverse proxy (out of scope) |
| Cost reporting | Full pricing machinery; prices are immutable snapshots | Real Gemini prices have not been supplied by the owner, so live Gemini calls are recorded as unpriced (NULL cost, never invented) |
| Model key management | Create, order, test, replace, delete; failover | Master-key rotation; per-key spending limits |
| Sandbox isolation | Docker hardening (no network, read-only, non-root, no capabilities, limits) | Stronger isolation (gVisor/rootless) before hosting for others (ADR-0050) |
| Security hardening for hosting | RLS, CSRF, rate limits, cookie flags | OD-14 trusted-proxy IP handling; OD-19 same-host frontend/API + CSP nonces; OD-20 non-superuser schema owner |

## 7. Planned (not started) functionality

From `IMPLEMENTATION_PLAN.md`: **8.4** safe workflow replay, **8.5** security review and load tests, **8.6** backup/restore and operational runbooks, **8.7** production deployment design. Follow-ups listed in `progress.md`: plan approval on the project page, an orphan-file sweep for artifacts, and stronger sandbox hardening.

## 8. Main entry points and critical flows

| Entry point | Purpose |
|---|---|
| `backend/app/main.py: create_app()` | API factory (no module-level app), lifespan (Redis, engines, autopilot loop) |
| `backend/app/worker/celery_app.py`, `tasks.py` | Celery app, Beat schedule, every job task and its outbox route |
| `backend/app/api/v1/router.py` | All `/api/v1` routers |
| `frontend/app/` | Next.js routes; `frontend/lib/api/endpoints.ts` is the typed API client |
| `scripts/dev.ps1 up` | Whole local stack (Docker, migrations, roles, seed, API, worker, Beat, web) |

**Critical flow (software project):**
1. **Request:** the person sends a prompt (`POST /workflows`, kind SOFTWARE_PROJECT).
2. **Plan:** the prompt is analysed (`workflow.analyze`), a plan is drafted (`workflow.plan`), then confirmed into tasks with pre-assigned agents and approved.
3. **Build:** at RUNNING, the scheduler dispatches ready tasks (`task.dispatch`). The agent proposes files, deterministic and semantic verification accept them, and `project.apply` commits the files to the project's Git workspace.
4. **Check:** after the last apply, `project.integrate` runs the stack's checks in the sandbox. If they pass, the project is COMPLETED and packaged. If they fail, fix tasks are scheduled; after the bounded rounds it is BLOCKED.
5. **Deliver:** the person downloads the VERIFIED ZIP, opens a live preview, or requests a change.

## 9. Module dependencies (backend)

```
api/v1 ──► services ──► repositories / models ──► db (async engine, RLS session user)
                │
                ├──► workflows/engine (only place that changes status; writes outbox rows)
                └──► planning/schema, dag (pure)      llm/keys (pure crypto)
worker/tasks ──► planning, execution/runner, verification, projects/*_job, sandbox, llm/gateway
llm/gateway ──► llm/litellm_adapter (only LiteLLM importer) | llm/mock ; services/usage
orchestration (LangGraph) ──► workflows/engine ; checkpoints (worker only)
```

## 10. Data model (summary)

37 tables. The core entities: `users`, `workspaces`, `workspace_members`, `agents`, `agent_versions`, `workflows`, `workflow_tasks`, `task_dependencies`, `workflow_plans`, `workflow_events` (append-only), `agent_executions`, `verification_results`, `human_interventions`, `approval_decisions`, `llm_usage`, `pricing_versions`, `model_prices`, `artifacts`, `workspace_applications`, `project_integrations`, `project_packages`, `project_previews`, `model_credentials`, `outbox_events`, `inbox_messages`, plus auth, idempotency, tool-invocation, selection and checkpoint tables. See `06_Database_Design/DATABASE_DESIGN.md`, which is generated from the live metadata.

## 11. External dependencies

- **AI providers** through LiteLLM (configured: Google Gemini; supported: Anthropic, OpenAI and others via workspace keys).
- **Docker Engine** (Docker Desktop on Windows) for PostgreSQL and Redis, and for the code sandbox and live previews.
- **GitHub Actions** for CI.
- No other runtime SaaS dependencies. Model prices are never fetched online.

## 12. Configuration

All settings come from `app.core.config.Settings` (pydantic-settings), reading the repo-root `.env` (gitignored). The sanitized template is `.env.example`, which uses only `change-me` placeholders. Groups: database and roles, Redis, auth (JWT keys, cookie flags, TTLs), model gateway (`MODEL_*`, including `MODEL_JOB_MODELS` and `MODEL_KEYS_MASTER_KEY`), storage roots (outside the repository), outbox and clean-up tuning, CORS origins. Production refuses placeholder secrets.

## 13. Testing and CI (existing)

- **Backend:** pytest unit and integration tests against real PostgreSQL and Redis. Integration tests isolate each run with their own database, roles and Redis db per xdist worker. Sandbox tests run real Docker containers and are marked `sandbox`.
- **Frontend:** Vitest + Testing Library (jsdom), ESLint, `tsc`, `next build`.
- **CI:** `backend-ci.yml` (Postgres/Redis services, sandbox image builds, ruff, mypy, alembic check, pytest -n 4) and `frontend-ci.yml`.
- **End-to-end:** a Playwright suite (`frontend/e2e/`, 18 journeys in Chrome against a disposable stack, `npm run test:e2e` or `scripts/check.ps1 -E2E`). It runs locally; it is not part of CI.
- **Not configured:** code coverage measurement, load or performance tests, dependency vulnerability scanning in CI.

## 14. Security controls (existing)

- **Request security:** cookie-only tokens (HttpOnly; SameSite=Lax), refresh-token rotation, CSRF on unsafe methods, Origin checks.
- **Credentials:** Argon2id passwords; hashed refresh, CSRF and invitation tokens.
- **Access control:** a fail-closed rate limiter; workspace role checks returning 404 to non-members; PostgreSQL RLS with restricted API and worker roles.
- **Secrets:** redacted from logs; never in error responses.
- **Untrusted output:** model output is treated as untrusted (delimited prompts, schema validation, no agent text in issues or logs).
- **Generated code:** sandboxed execution; secret scan before packaging.
- **Model keys:** encrypted at rest.

## 15. Missing documentation (before this submission)

- The README described v0.1.0 / Phase 1 and was out of date by roughly 80 steps.
- There was no SRS, HLD/LLD, API reference, database reference, user manual, deployment guide, threat model, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` or `SUPPORT.md`.
- There was no license file: the project currently declares **no open-source license** (all rights reserved by default).
- There were no architecture diagrams outside the ADR text.

## 16. Technical limitations

- **Single host:** live previews and sandbox checks need Docker on the AgentFlow host.
- **Windows-first tooling:** the developer scripts are PowerShell. The backend and frontend are cross-platform, and CI runs on Linux.
- **Celery on Windows** uses the solo pool, so one worker runs one job at a time.
- **No measured coverage, load capacity or formal security audit.**
- **Software-project generation** is limited to the four curated stacks.

## 17. Recommendations

1. Choose and add a license before publishing the repository as open source.
2. Complete Steps 8.5–8.7 (security review, backups, deployment design) before any hosted use.
3. Add coverage measurement (pytest-cov, Vitest coverage) and a dependency audit to CI.
4. Run the existing Playwright end-to-end suite in CI (it currently runs only locally).
5. Supply real model prices so cost reports are complete.
