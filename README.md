# AgentFlow

**From one prompt to verified work: a self-hosted multi-agent AI platform that plans, builds, tests in a sandbox and packages software you can trust.**

[![backend-ci](https://github.com/CodeWithShivram/AgentFlow/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/CodeWithShivram/AgentFlow/actions/workflows/backend-ci.yml)
[![frontend-ci](https://github.com/CodeWithShivram/AgentFlow/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/CodeWithShivram/AgentFlow/actions/workflows/frontend-ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-sandbox-2496ED?logo=docker&logoColor=white)

## Description

AgentFlow orchestrates specialised AI agents (Developer, Frontend Developer, QA, Researcher, Analyst, Writer, General) to deliver finished work, not just model output:
- a request is **analysed** and **planned** as a validated task graph;
- tasks run **in parallel** under limits, budgets and deadlines;
- every result is **verified by the platform**: deterministic rules plus an independent AI review;
- **software projects** are written into a per-project Git repository, checked in an isolated Docker sandbox (type checks, tests, build, headless-browser test of planned user flows), automatically fixed within bounds, and packaged as a **verified ZIP**.

Status: Phases 1–7 and 9 of the [implementation plan](IMPLEMENTATION_PLAN.md) are complete (85 steps; latest changes in [CHANGELOG.md](CHANGELOG.md)). Hosting hardening (Steps 8.4–8.7) is not started; see [Known limitations](#known-limitations).

## Problem

A single AI model call is not a dependable way to finish real work:
- it has no plan and no independent verification;
- generated code runs wherever you paste it;
- there is no human oversight or cost control;
- one rate-limited key stops everything.

AgentFlow is the platform around the models that fixes this. ([Problem statement](submission/01_Project_Overview/PROBLEM_STATEMENT.md))

## Key features

- **Planning:** prompt analysis with clarifying questions; versioned plan drafts validated as a DAG; approval policies.
- **Execution:** dependency-aware parallel scheduling; bounded retries, reassignment and escalation; recovery of lost work.
- **Verification the agent cannot bypass:** a database trigger allows only platform-verified tasks to complete.
- **Software projects:** curated stacks (Python CLI/API, FastAPI + HTML web app, Node/TypeScript, React/Vite) and an integration gate in the sandbox with browser flows and screenshots. Failing checks get automatic fixes (jointly for code and its tests). Also: verified ZIPs with a build report, change requests, re-checks, **live preview** (isolated network, localhost only) and **Build it for me**.
- **People in control:** roles (owner, admin, member, viewer), clarifications, approvals with an immutable audit, pauses, deadlines and budgets.
- **Honest accounting:** a usage row per model call, immutable price snapshots, cost bases never mixed, analytics, a timeline, reports and a build-quality panel.
- **Bring your own model keys:** encrypted (AES-256-GCM), tried in order with failover when a key is rate limited or out of credit, and a model per job (planning, building, fixing, reviewing).

Status-labelled list: [FEATURES.md](submission/01_Project_Overview/FEATURES.md).

## Screenshots

| Projects | Project page |
|---|---|
| ![Projects](submission/11_User_Documentation/screenshots/03-projects.png) | ![Project page](submission/11_User_Documentation/screenshots/05-project-page.png) |
| **Model providers** | **An app AgentFlow generated and tested** |
| ![Model providers](submission/11_User_Documentation/screenshots/07-settings-model-providers.png) | ![Generated tip calculator](submission/11_User_Documentation/screenshots/generated-tip-calculator-flow-1.png) |

## Architecture

![High-level architecture](submission/03_System_Architecture/diagrams/png/02_high_level_architecture.png)

A **modular monolith**:
- **Processes:** a FastAPI API (validation, auth, services; it never calls models or the broker), Celery workers and Beat (all slow or risky work), and a Next.js frontend.
- **Data:** **PostgreSQL** is the single source of truth, with **row-level security**. Work is dispatched through a **transactional outbox**. **Redis** is transport only.
- **Generated code** runs only in hardened Docker containers.

See the [HLD](submission/03_System_Architecture/HLD.md), [LLD](submission/04_Technical_Design/LLD.md), the [16 diagrams](submission/03_System_Architecture/diagrams/README.md) and the [83 ADRs](docs/ADR/).

## Technology stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2.1 (async + sync), Alembic, Celery 5.7, LangGraph, LiteLLM, cryptography |
| Data | PostgreSQL 18.6 (RLS), Redis 8.10 |
| Frontend | Next.js 16 (App Router), React 19, TypeScript strict, Tailwind CSS 4, Radix UI, TanStack Query, zod |
| Execution | Docker sandbox images: Python, FastAPI + Playwright/Chromium, Node/TypeScript, React/Vite |
| Quality | ruff, mypy (strict), pytest + xdist, Vitest + Testing Library, Playwright, ESLint |
| CI | GitHub Actions (`backend-ci`, `frontend-ci`) |

## Repository structure

| Path | Contents |
|---|---|
| `backend/` | FastAPI API + Celery worker (`app/`), tests (`tests/unit`, `tests/integration`), migrations (`alembic/`) |
| `frontend/` | Next.js app (`app/`, `features/`, `lib/api/`, `components/`), Vitest tests, Playwright E2E (`e2e/`) |
| `infrastructure/` | Docker Compose (PostgreSQL, Redis) and sandbox image Dockerfiles |
| `scripts/` | `dev.ps1` (whole stack), `check.ps1`, `quick.ps1`, `infra.ps1`, `sandbox.ps1`, `live-smoke.ps1` |
| `docs/` | ADRs, [testing guide](docs/TESTING.md), [detailed setup and operations reference](docs/REFERENCE.md) |
| `submission/` | Portfolio documentation: overview, SRS, HLD/LLD, API, database, testing, security, deployment, user manual |

## Installation

Prerequisites: [uv](https://docs.astral.sh/uv/) (then `uv python install 3.12`), Node.js 24 with npm, and Docker Desktop.

```powershell
git clone https://github.com/CodeWithShivram/AgentFlow.git
cd AgentFlow
Copy-Item .env.example .env          # replace every change-me
cd backend;  uv sync;  cd ..
cd frontend; npm ci;   cd ..
powershell -ExecutionPolicy Bypass -File scripts/sandbox.ps1 build
```

Full guide: [INSTALLATION_GUIDE.md](submission/11_User_Documentation/INSTALLATION_GUIDE.md).

## Quick start

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 up      # web http://localhost:3000, API http://localhost:8010
```

1. Sign up.
2. Go to **Projects → New project** and describe an app.
3. Press **Build it for me**.
4. Download the verified ZIP or start a live preview.

See the [Quick start](submission/11_User_Documentation/QUICK_START.md) and the [User manual](submission/11_User_Documentation/USER_MANUAL.md).

## Environment configuration

All settings come from the repo-root `.env` (template: [`.env.example`](.env.example); never commit `.env`). Groups:
- database and role passwords;
- Redis;
- JWT keys and cookie flags;
- models: `MODEL_PROVIDER`, `MODEL_NAME`, `MODEL_API_KEY`, `MODEL_FALLBACK_NAME`, `MODEL_JOB_MODELS`, `MODEL_KEYS_MASTER_KEY`;
- storage roots outside the repository;
- CORS origins.

`APP_ENV=production` refuses placeholder secrets. See the [Developer guide](submission/07_Implementation_Guide/DEVELOPER_GUIDE.md).

## API documentation

97 operations under `/api/v1`, cookie-authenticated with CSRF protection: [API_DOCUMENTATION.md](submission/05_API_Documentation/API_DOCUMENTATION.md) and [openapi.json](submission/05_API_Documentation/openapi.json), both generated from the code. A running API serves interactive docs at `http://localhost:8010/docs` (non-production). Database reference: [DATABASE_DESIGN.md](submission/06_Database_Design/DATABASE_DESIGN.md).

## Testing

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1        # all gates (add -E2E for Playwright)
powershell -ExecutionPolicy Bypass -File scripts/quick.ps1 -Tests  # changed files + backend unit tests
```

Last full run (2026-11-29): backend **1,496 passed, 2 skipped**; frontend **226 passed**; Playwright end-to-end **18/18 journeys passed**; ruff, mypy strict, alembic check, ESLint, tsc and the production build all clean. Reports and evidence: [08_Testing_And_Quality](submission/08_Testing_And_Quality/). How the suites are organised: [docs/TESTING.md](docs/TESTING.md).

## Deployment

Supported today: a single host with `scripts/dev.ps1 up`. Production guidance (reverse proxy with TLS on one host name, backups, monitoring) and what must be done first: [Deployment guide](submission/10_Deployment_And_DevOps/DEPLOYMENT_GUIDE.md).

## Security

- **Sessions:** Argon2id passwords; cookie-only tokens with rotation and reuse detection; CSRF and Origin checks; fail-closed rate limits.
- **Access:** roles plus PostgreSQL row-level security.
- **Secrets:** encrypted model keys, secret redaction in logs, secret-scanned packages.
- **Generated code:** a hardened sandbox and isolated previews.

Assessment and threat model: [SECURITY_ASSESSMENT.md](submission/09_Security/SECURITY_ASSESSMENT.md). No formal audit has been performed. Report vulnerabilities privately (see [SUPPORT.md](SUPPORT.md)).

## Roadmap

Security review and load tests → backups and runbooks → production deployment design → plan approval on the project page → code browser → push to GitHub → per-key spending limits. Full list: [FUTURE_ENHANCEMENTS.md](submission/01_Project_Overview/FUTURE_ENHANCEMENTS.md).

## Known limitations

- Not yet ready for hosted multi-user deployment (open items OD-14, OD-19, OD-20; Steps 8.5–8.7).
- Docker-level sandbox isolation only.
- Previews are reachable from the AgentFlow host only.
- Costs need operator-supplied prices.
- Developer scripts are Windows/PowerShell.
- No measured coverage or load tests.

Details: [SCOPE_AND_LIMITATIONS.md](submission/01_Project_Overview/SCOPE_AND_LIMITATIONS.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) (engineering rules in [CLAUDE.md](CLAUDE.md)) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

**No license has been chosen yet.** Without a license file, the code is under exclusive copyright by default: others may view it on GitHub but have no permission to use, copy, modify or distribute it. Adding an open-source license (for example MIT or Apache-2.0) is a decision for the owner.

## Acknowledgments

Built on FastAPI, SQLAlchemy, Alembic, Celery, Redis, PostgreSQL, LangGraph, LiteLLM, Next.js, React, Radix UI, Tailwind CSS, TanStack Query, Playwright, Mermaid and Docker.
