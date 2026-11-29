# AgentFlow Implementation Plan

Statuses: `NOT_STARTED` · `IN_PROGRESS` · `BLOCKED` · `DONE`
Every step ends with exactly one verified commit (see `CLAUDE.md`). Complete and verify each phase before starting the next.

Phase 1 steps come directly from the handoff (§17). Phases 2–8 are numbered here from the handoff's phase bullets; refine their acceptance criteria at the start of each phase and record changes in this file.

---

## Phase 1 — Foundation

| Step | Title | Status | Commit |
|---|---|---|---|
| 1.0 | Repository reconnaissance and implementation plan | DONE | `16a9b59` |
| 1.1 | Monorepo and developer tooling | DONE | `80e28ce` |
| 1.2 | Local infrastructure (PostgreSQL, Redis) | DONE | `9f8a550` |
| 1.3 | Backend foundation | DONE | `44eef4a` |
| 1.4 | Database and migrations | DONE | `9543279` |
| 1.5 | Authentication and workspace authorization | DONE | `7eded85` |
| 1.6 | Agent registry CRUD | DONE | `baaedb9` |
| 1.7 | Workflow and task management | DONE | `82483e6` |
| 1.8 | Background execution foundation | DONE | `51e03f5` |
| 1.9 | Frontend application | DONE | `b3cce86` |
| 1.9a | Database hardening: row-level security (OD-13, OD-15, OD-10) | DONE | `889d989` |
| 1.10 | Phase 1 integration and release v0.1.0 | DONE (CI not yet run on GitHub) | see `progress.md`; tag `v0.1.0` |

### 1.0 — Repository reconnaissance and implementation plan
- Depends on: —
- Acceptance: repo root confirmed; Git initialized with remote; tools inventoried; `CLAUDE.md`, `progress.md`, `IMPLEMENTATION_PLAN.md`, initial ADRs created; blockers and open decisions recorded; no application code.
- Commit: `docs: establish AgentFlow implementation plan`

### 1.1 — Monorepo and developer tooling
- Depends on: 1.0; OD-7 resolved (uv.lock).
- Acceptance: `backend/` with `pyproject.toml` (Python 3.12, FastAPI, Ruff, pytest, pinned/locked deps) and a health-only API; `frontend/` Next.js App Router + strict TS + Vitest with a minimal shell; `.env.example`; README with exact runtime versions; lint/format/test commands work; both apps start.
- Commit: `chore: initialize AgentFlow monorepo`

### 1.2 — Local infrastructure
- Depends on: 1.1; Docker Desktop running.
- Acceptance: `infrastructure/docker/docker-compose.yml` with PostgreSQL and Redis bound to `127.0.0.1`, named volumes, health checks; documented start/stop/logs/reset; host connection verified; routine reset does not delete volumes.
- Commit: `infra: add local PostgreSQL and Redis`

### 1.3 — Backend foundation
- Depends on: 1.2.
- Acceptance (as revised by the owner's Step 1.3 brief): Pydantic Settings from the root `.env` with validation and dev/test/prod behaviour; JSON logging with request IDs and secret redaction; request ID middleware; centralized exception handling with the standard error shape; SQLAlchemy 2 **async** engine/session with psycopg 3 (ADR-0005); async Redis client; lifespan-managed cleanup; `/api/v1/health/{live,ready,db,redis}` (owner chose `db` over the handoff's `database`); unit and real-infrastructure integration tests.
- Commit: `feat(backend): establish API and infrastructure foundation`

### 1.4 — Database and migrations
- Depends on: 1.3; OD-4 resolved (ADR-0006).
- Acceptance: models and an Alembic migration for users, workspaces, workspace_members, agents, agent_versions, workflows, workflow_tasks, task_dependencies, workflow_events and idempotency_keys; UUID PKs, UTC timestamps, naming convention, FKs, indexes, unique and check constraints; workspace isolation through composite FKs; append-only events trigger; idempotency service (409 on payload mismatch, exactly-once under concurrency, atomic with the business change, no secrets cached, documented expiry and cleanup); fresh upgrade, downgrade, rollback/reapply and stairway tests on disposable databases; no model/migration drift.
- Commit: `feat(database): add core AgentFlow schema and migrations`

### 1.5 — Authentication and workspace authorization
- Depends on: 1.4; OD-1, OD-2, OD-3 resolved (ADR-0007).
- Acceptance (as revised by the owner's Step 1.5 brief): register/login/refresh/logout/me; Argon2id; JWT access tokens (kid key ring, pinned algorithm, iss/aud/exp/nbf validated, no roles); hashed opaque refresh tokens with rotation, family revocation on reuse; cookie-only transport (HttpOnly, SameSite, host-only, Secure in production, restricted refresh path); session-bound CSRF tokens; Origin validation; strict CORS; cookie-based WebSocket auth; personal workspace + OWNER membership created atomically at signup; invitations; centralized RBAC returning 404 to non-members; Redis rate limiting failing closed; RLS designed (enabling tracked as OD-13); tests for auth, rotation, reuse, expiry, logout, signup rollback, RBAC, isolation, concurrency, cookies and log hygiene.
- Commit: `feat(auth): add authentication and workspace RBAC`

### 1.6 — Agent registry CRUD
- Depends on: 1.5.
- Acceptance (as revised by the owner's Step 1.6 brief): agent definitions with draft, revision and immutable published versions; strict configuration schema (instruction and model references, catalog capabilities and tools, secret references only); six built-ins seeded from configuration; list/create/get/update-draft/publish/activate/deactivate/versions APIs; dynamic proposals with separate storage, frozen content, authorized approval (not by the author), approval not activating; OWNER required for HIGH-risk tools; tasks pin exact agent versions; append-only audit; tests for CRUD, isolation, RBAC, immutability, version pinning, validation, proposals, tool permissions, concurrency and audit (ADR-0008).
- Commit: `feat(agents): implement agent registry and versioning`

### 1.7 — Workflow and task management
- Depends on: 1.6; OD-5 and OD-11 resolved (ADR-0009).
- Acceptance (as revised by the owner's Step 1.7 brief): workflow create/list/detail with idempotent creation; task CRUD; dependencies with self/duplicate/cross-workflow/cycle rejection; central workflow and task transition services implementing the approved matrices with actor rules; row locks plus revisions for concurrency; events written atomically; `budget_limit`/currency validation; assignment pinning the active published agent version with skill checks; completion only when required tasks are COMPLETED; workflow kept consistent with task state; tests for every transition, DAG rules, isolation, concurrency, idempotency, events, budget and migrations.
- Commit: `feat(workflows): implement workflow and task management`

### 1.8 — Background execution foundation
- Depends on: 1.7; OD-8, OD-9, OD-12 resolved (ADR-0010).
- Acceptance (as revised by the owner's Step 1.8 brief): Celery + Redis (JSON only, late acks, prefetch 1, execution/maintenance queues, Windows solo pool, worker and Beat entry points); transactional outbox written with the state change, relay with SKIP LOCKED claims, leases, lease-guarded acknowledgement, retained failures and at-least-once semantics; idempotent consumers via inbox; sync worker sessions as a restricted non-superuser role; mock execution recording `agent_executions`; hourly bounded idempotent cleanup preserving security records; real PostgreSQL/Redis tests including a real-worker end-to-end test.
- Commit: `feat(execution): add reliable background execution with Celery`

### 1.9 — Frontend application
- Depends on: 1.5–1.8 APIs; OD-6 resolved (ADR-0011).
- Acceptance, as revised by the owner's Step 1.9 brief:
  - **Built on the real API only:** no mock production APIs, fake authentication or invented metrics.
  - **Shell:** responsive app shell with mobile navigation.
  - **Auth:** cookie authentication with CSRF; serialized refresh; expiry handling.
  - **Features:**
    - a dashboard;
    - agents, versions and proposals;
    - workflows with filters and pagination, tasks, dependencies, assignment, lifecycle actions, revision conflicts, budget and currency;
    - execution monitoring by polling;
    - members and invitations.
  - **Robustness and accessibility:** the 401/403/404/409/422/429/5xx errors handled; no silent retries of writes; accessible and responsive.
  - **Tests:** Vitest unit/component/integration tests, and 11 Playwright journeys against the real backend.
  - **Backend:** the smallest additions where a gap blocked a screen. These are `GET /agent-catalog` and `GET .../tasks/{id}/executions`; the other gaps are documented below.
- Commit: `feat(frontend): add AgentFlow web application`

#### Step 1.9 API gaps
The UI states each of these where it applies; none is faked.

| Gap | Today | Smallest compatible backend change |
|---|---|---|
| Agent options (capabilities, categories, tools) | **Added in 1.9:** `GET /api/v1/agent-catalog` | — |
| Task execution attempts | **Added in 1.9:** `GET .../workflows/{id}/tasks/{task_id}/executions` | — |
| Change a member's role, remove a member | Members page explains it is unavailable | `PATCH`/`DELETE /workspaces/{id}/members/{user_id}` (ADMIN+, OWNER for admins), reusing the invite role rules |
| Rename a workspace | Settings are read-only | `PATCH /workspaces/{id}` with `name` (ADMIN+) |
| Change password or email | Account page is read-only | `POST /auth/password` (current + new password; revokes other sessions) |
| Notifications | The bell opens Activity | A notifications table + `GET /notifications` (Phase 6/8) |
| Workspace-wide activity feed | Activity merges the events of the 10 newest workflows (first 500 events each) | `GET /workspaces/{id}/events?after=` across workflows |
| Aggregate counts | Dashboard uses `?status=X&limit=1` totals (13 requests) | `GET /workspaces/{id}/workflows/summary` returning counts by status |
| Recently updated ordering | Lists are newest-created first | `sort=updated_at` on the list endpoints |
| Spend and token usage | "Not measured yet (Phase 2)" | Model gateway usage records (Phase 2) |
| Live push | Polling the event log with backoff | SSE stream of workflow events (Phase 4) |

### 1.9a — Database hardening: row-level security
- Inserted by the owner before 1.10 (separate step and commit). Resolves OD-13, OD-15, OD-10 (ADR-0012).
- Acceptance:
  - **Roles:** the API connects as a restricted `agentflow_api` role (no superuser, no BYPASSRLS, owns nothing).
  - **Policies:** `ENABLE`/`FORCE` RLS policies on every workspace-owned table, through group roles. Workers keep a platform policy.
  - **Context:** a per-transaction `app.user_id` context set by authentication and registration.
  - **Joining:** a user can join a workspace only as its owner or with an invitation. Built-in agents are read-only.
  - **Tests:** isolation proven with unfiltered SQL; no context left over on pooled connections; every API integration test runs as the restricted role.
  - **OD-15:** a `(workspace_id, lower(name))` unique index, with the concurrent-race test.
  - **OD-10:** tests use `httpx2`.
- Commit: `feat(security): enable PostgreSQL row-level security`

### 1.10 — Phase 1 integration and release
- Depends on: 1.1–1.9.
- Acceptance: full backend and frontend suites pass; migrations from clean state; frontend, API, worker, PostgreSQL, Redis running together; registration/login, workspace isolation, agent CRUD, workflow/task CRUD and mock worker verified; GitHub Actions CI (backend-ci, frontend-ci) green; README, progress and release notes updated.
- Owner decisions (2026-11-12): RLS delivered first as Step 1.9a; no push, so "CI green" is verified by running both workflows' commands in Linux containers (Python 3.12 / Node 24) and becomes confirmed on the first push; local annotated tag `v0.1.0`.
- Delivered: `.github/workflows/backend-ci.yml` and `frontend-ci.yml`; `CHANGELOG.md` (release notes); full stack (API, worker, Beat, PostgreSQL, Redis, frontend) verified from a clean database by the Playwright journeys.
- Commit: `release: complete AgentFlow foundation v0.1.0`

---

## Phase 2 — Intelligent planning

| Step | Title | Status |
|---|---|---|
| 2.1 | Model gateway abstraction and mock model adapter | DONE (ADR-0013) — `d2aef8f` |
| 2.2 | Structured prompt analysis (requirements/constraints) | DONE (ADR-0014) — `8dffe47` |
| 2.3 | Planner output schema, task decomposition, acceptance criteria | DONE (ADR-0015) — `f1d8476` |
| 2.4 | DAG validation and plan preview API | DONE (ADR-0016) — `8389c82` |
| 2.5 | User plan confirmation before execution | DONE (ADR-0017) — `83b7ccc` |

Acceptance (phase): deterministic tests with mock model responses; invalid plans/cycles rejected; plan visible before execution.

## Phase 3 — Specialized agents

| Step | Title | Status |
|---|---|---|
| 3.1 | BaseAgent contract and AgentSubmission schema | DONE (ADR-0018) — `61ac0ef` |
| 3.2 | Tool registry and server-side permission enforcement | DONE (ADR-0019) — `54bf1d4` |
| 3.3 | LiteLLM integration behind gateway adapter + provider usage capture | DONE (ADR-0020) — `3abd85a` |
| 3.4 | Research, Analyst, Writer, General agents | DONE (ADR-0021) — `d51668f` |
| 3.5 | Developer and QA agents (no unsafe shell/code execution) | DONE (ADR-0022) — `46cb587` |
| 3.6 | Rule-based agent selection with persisted rationale | DONE (ADR-0023) — `3fbde4f` |
| 3.7 | Agent proposal workflow with admin approval before activation | DONE (ADR-0024) — `437faab` |

## Phase 4 — Orchestration and scheduling

| Step | Title | Status |
|---|---|---|
| 4.1 | LangGraph workflow state and nodes | DONE (ADR-0025) — `de4da58` |
| 4.2 | PostgreSQL checkpoint persistence | DONE (ADR-0026) — `c7657ef` |
| 4.3 | Celery dispatch and worker lifecycle (outbox hardening, idempotent claims) | DONE (ADR-0027) — `c23c846` |
| 4.4 | Dependency-aware scheduling and concurrency limits | DONE (ADR-0028) — `77b61c4` |
| 4.5 | Cancellation and restart recovery | DONE (ADR-0029) — `a737bec` |
| 4.6 | Parallel and sequential execution tests | DONE (`docs/TESTING.md`; ADR-0028 amended) — `cd50ba2` |

## Phase 5 — Verification and recovery

| Step | Title | Status |
|---|---|---|
| 5.1 | Deterministic verification layer | DONE (ADR-0030) — `fdda86b` |
| 5.2 | Semantic evaluation with structured evidence | DONE (ADR-0031) — `7f7805a` |
| 5.3 | Rework instructions, bounded retries and reassignment | DONE (ADR-0032) — `7ec5310` |
| 5.4 | Replan with DAG validation | DONE (ADR-0033) — `0012bb7` |
| 5.5 | Escalation policies; only platform verification accepts tasks | DONE (ADR-0034) — `f51f77f` |

## Phase 6 — Human intervention

| Step | Title | Status |
|---|---|---|
| 6.1 | Clarification and approval request model/API | DONE (ADR-0035) — `92e5327` |
| 6.2 | Workflow pause/resume | DONE (ADR-0036) — `4ba0be9` |
| 6.3 | Expiration and rejection behaviour | DONE (ADR-0037) — `0386fba` |
| 6.4 | Approval audit records and per-action authorization | DONE (ADR-0038) — `abb273c` |

## Phase 7 — Observability and cost

| Step | Title | Status |
|---|---|---|
| 7.1 | Centralized usage tracker and pricing snapshots | DONE (ADR-0039) — `b3db0ee` |
| 7.2 | Cost calculation and reconciliation (actual vs estimated) | DONE (ADR-0040; includes budget enforcement) — `ef2599a` |
| 7.3 | Per-workflow/agent/model breakdown and analytics API | DONE (ADR-0041) — `bbbaeb3` |
| 7.4 | Event timeline and execution report | DONE (ADR-0042) — `8646e45` |
| 7.5 | Latency, retry and failure metrics | DONE (ADR-0043) — `ec97575` |

## Phase 8 — Product completion

| Step | Title | Status |
|---|---|---|
| 8.1 | Workflow DAG visualization | DONE (ADR-0044) — `04003a3` |
| 8.2 | Analytics and final report UI | DONE (ADR-0045) — see `progress.md` |
| 8.3 | Artifact management (storage interface, checksums, scoping) | MOVED to Step 9.1 (ADR-0046) |
| 8.4 | Safe workflow replay | NOT_STARTED (after Phase 9) |
| 8.5 | Security review and load tests | NOT_STARTED (after Phase 9) |
| 8.6 | Backup/restore and operational runbooks | NOT_STARTED (after Phase 9) |
| 8.7 | Production deployment design (design only) | NOT_STARTED (after Phase 9) |

## Phase 9 — Software project generation (ADR-0046)

Inserted by the owner on 2026-11-26 from `docs/AgentFlow_Claude_Code_Master_Playbook.txt`. Goal: one prompt → approved plan → agents build in isolation → platform integrates and verifies in a sandbox → downloadable, tested ZIP.

| Step | Title | Status |
|---|---|---|
| 9.0 | Rebaseline, product direction ADR and Phase 9 plan (docs only) | DONE (ADR-0046) |
| 9.1 | Artifact storage: storage interface, local root, checksums, RLS-scoped metadata, download API (was 8.3) | DONE (ADR-0047) |
| 9.2 | Software project kind and plan schema v2 (stack profile, file ownership, effort) | DONE (ADR-0048) |
| 9.3 | Project workspace: platform applies verified proposals in dependency order with ownership checks | DONE (ADR-0049) |
| 9.4 | Docker sandbox runner and stack profile images (fail closed; threat model) | DONE (ADR-0050) |
| 9.5 | Execution checks and project integration gate feeding verification and rework | DONE (ADR-0051; automatic targeted rework deferred) |
| 9.6 | Secure ZIP packaging, README and build report, download | DONE (ADR-0052) |
| 9.7 | Project UX, weighted progress and time-remaining range | DONE (ADR-0053) |
| 9.8 | End-to-end prompt → ZIP journey (mock provider); release v0.2.0 | DONE (ADR-0054); local tag `v0.2.0` |
| 9.9 | Integration rework: fix tasks for the owners of failing files, bounded rounds | DONE (ADR-0056) |
| 9.10 | Web UI projects: `python-3.12-web` profile, Frontend Developer, static and headless-browser checks, page preview | DONE (ADR-0057) |
| 9.11 | Delete projects: admin soft delete of idle workflows, worker purge of workspace and files | DONE (ADR-0058) |
| 9.12 | Change projects: follow-up changes to a completed project from its verified code, re-verified end to end | DONE (ADR-0059) |
| 9.13 | Delete any workflow from its page (shared delete action) | DONE (ADR-0058 amendment) |
| 9.14 | Sample data: data apps seed records on first run; the web UI check fails an all-empty first page | DONE (ADR-0060) |
| 9.15 | Starter files: new web code starts from the profile's working index.html and main.py (contract v6) | DONE (ADR-0061) |
| 9.16 | Browser flow checks: planned user flows run in Chromium in the sandbox (contract v7) | DONE (ADR-0062) |
| 9.17 | Build it for me: one-click client-side autopilot from prompt to running build | DONE (ADR-0063) |
| 9.18 | One-command local stack (`scripts/dev.ps1`), API on 8010, guard against other AgentFlow processes | DONE (ADR-0064) |
| 9.19 | Quick checks on changed files (`scripts/quick.ps1`); `sandbox` test marker (a fast tier was measured and dropped) | DONE (ADR-0065) |
| 9.20 | Model retry and fallback for transient provider errors | DONE (ADR-0066) |
| 9.21 | Project page: planned flows, "Verified: N checks · M user flows", versions chain | DONE (ADR-0059/0062 notes) |
| 9.22 | Run guide in every build report (port 8001) | DONE (ADR-0067) |
| 9.23 | Re-run checks on a completed project (re-checks never change status or packages) | DONE (ADR-0068) |
| 9.24 | What changed: files added, changed, removed per change-project package | DONE (ADR-0069) |
| 9.25 | Edit the planned user flows before building or while paused/blocked | DONE (ADR-0070) |
| 9.26 | One-command live smoke test (`scripts/live-smoke.ps1`) | DONE (ADR-0071) |
| 9.27 | Starters for data apps (lifespan tables, `with TestClient`) and command-line tools | DONE (ADR-0072) |
| 9.28 | Projects list search and status filter; Duplicate as new project | DONE (ADR-0073) |
| 9.29 | Browser notification when a build finishes or needs you (page open) | DONE (ADR-0073) |
| 9.30 | A screenshot after each user flow, shown as a strip | DONE (ADR-0074) |
| 9.31 | Hourly sweep of sandbox leftovers (containers, temp copies) | DONE (ADR-0075) |
| 9.32 | Parallel test runs (pytest-xdist, per-process DB, roles and Redis db): gate 10–15 → 4–7 min | DONE (ADR-0076) |
| 9.33 | Server-side Build it for me (API autopilot as the person; works with the page closed) | DONE (ADR-0077) |
| 9.34 | Live preview of generated web apps (internal network + localhost gateway, 15-minute expiry) | DONE (ADR-0078) |
| 9.35 | React website stack profile (Vite + React + TypeScript; browser checks and live preview) | DONE (ADR-0079) |
| 9.36 | Planned flows as the shared specification of the page (planner and task rules) | DONE (ADR-0080) |
| 9.37 | Joint fixes for code and its tests; why a project needs a person (incl. stalled) | DONE (ADR-0081) |
| 9.38 | Workspace model keys: encrypted storage, Model providers page, ordered failover, per-key tracking | DONE (ADR-0082) |
| 9.39 | Models per job (planning, building, fixing, reviewing) and a build-quality panel | DONE (ADR-0083) |

Acceptance (phase): the playbook's §16 test passes with the mock provider. A project is COMPLETED only when every required task and the integration gate pass; otherwise it is shown as FAILED, BLOCKED or PARTIAL with reasons. Each step refines its acceptance criteria at its start.

### Playbook roadmap → repository steps
| Playbook step | Repository status |
|---|---|
| 1.9 Frontend foundation | Done as 1.9 (`b3cce86`); the project-centric screens are 9.7 |
| 1.10 Security boundary / RLS | Done as 1.9a (`889d989`); OD-20 still open |
| 2.0 Project generation domain | 9.2 (a workflow kind, not a new aggregate) |
| 2.1 Model provider abstraction | Done as 2.1, 3.3, 7.1, 7.2 |
| 2.2 Orchestrator and planner | Done as 2.2–2.5, 5.4, 6.1; software plan fields in 9.2 |
| 2.3 Specialist agent runtime | Done as 3.1–3.7 |
| 2.4 Isolated coding workspaces | 9.3 and 9.4 |
| 2.5 Parallel delegation | Done as 4.1–4.6 (OD-17 in 4.5) |
| 2.6 Integration and quality gates | Partly done as 5.1–5.5 (OD-18 in 4.3); executed checks in 9.5 |
| 2.7 Artifact packaging | 9.1 and 9.6 |
| 2.8 Product polish | 9.7, 9.8, then 8.4–8.7 |

---

## Open decisions (must be resolved before the listed step)

| ID | Decision | Needed by | Notes |
|---|---|---|---|
| OD-1 | ~~Access token format~~ **Resolved 2026-11-07: JWT access + hashed rotating refresh tokens (ADR-0007)** | 1.5 | Approved by owner. |
| OD-2 | ~~Browser auth transport~~ **Resolved 2026-11-07: HttpOnly cookies + CSRF + Origin checks (ADR-0007)** | 1.5 | Approved by owner. |
| OD-3 | ~~Workspace on registration~~ **Resolved 2026-11-07: personal workspace + OWNER, atomically (ADR-0007)** | 1.5 | Approved by owner. |
| OD-4 | ~~Idempotency key storage~~ **Resolved 2026-11-07: `idempotency_keys` table (ADR-0006)** | 1.4 | Approved by owner. |
| OD-5 | ~~Budget field naming~~ **Resolved 2026-11-09: `budget_limit` everywhere, no alias (ADR-0009)** | 1.7 | Approved by owner. |
| OD-6 | ~~Frontend component system~~ **Resolved 2026-11-09: shadcn/ui (in-repo) on Radix, Tailwind, React Hook Form + Zod, TanStack Query (ADR-0011)** | 1.9 | Approved by owner in the Step 1.9 brief. |
| OD-7 | ~~Python dependency locking~~ **Resolved 2026-11-07: uv project + `uv.lock`** | 1.1 | Approved by owner. |
| OD-8 | ~~Outbox scope~~ **Resolved 2026-11-09: minimal reliable outbox now, advanced recovery in Phase 4 (ADR-0010)** | 1.8 | Approved by owner. |
| OD-9 | ~~Worker DB access~~ **Resolved 2026-11-09: sync SQLAlchemy + psycopg 3 as restricted `agentflow_worker` (ADR-0010)** | 1.8 | Approved by owner. |
| OD-10 | ~~Replace `httpx` with `httpx2`~~ **Resolved 2026-11-12 in Step 1.9a (ADR-0012)** | before 1.10 | Tests use `httpx2`; the deprecation warning is gone. |
| OD-11 | ~~Workflow statuses~~ **Resolved 2026-11-09: 10 statuses and approved transition matrices (ADR-0009)** | 1.7 | Approved by owner. |
| OD-12 | ~~Cleanup scheduling~~ **Resolved 2026-11-09: hourly Celery Beat cleanup (ADR-0010)** | 1.8 | Approved by owner. |
| OD-13 | ~~Enable PostgreSQL row-level security~~ **Resolved 2026-11-12 in Step 1.9a (ADR-0012)** | before 1.10 (owner-scheduled) | Restricted `agentflow_api` role, per-transaction `app.user_id`, policies via group roles, tests. Non-superuser schema owner moved to OD-20. |
| OD-14 | Trusted reverse-proxy client IP handling for rate limits | before any proxied deployment | Rate limits use the direct peer IP today. |
| OD-15 | ~~Database-level case-insensitive agent names~~ **Resolved 2026-11-12 in Step 1.9a (ADR-0012)** | before 1.10 | Unique index `uq_agents_workspace_id_lower_name`. |
| OD-16 | ~~Replanning / recovery for tasks blocked by a cancelled dependency~~ **Resolved 2026-11-15 in Step 5.4 (ADR-0033)** | Phase 5 | A paused or blocked workflow's remaining work can be replanned and confirmed. |
| OD-17 | ~~Recover executions stranded by a worker crash after claim (task stays IN_PROGRESS)~~ **Resolved 2026-11-14 in Step 4.5 (ADR-0029)** | Step 4.5 | Time-based recovery sweep; lost attempts retried automatically within the attempt limit. |
| OD-18 | ~~Surface and replay FAILED outbox events; dead-letter tooling~~ **Resolved 2026-11-14 in Step 4.3 (ADR-0027)** | Phase 4 | Failed jobs listed per workflow and workspace; ADMIN retry with an audit event. |
| OD-19 | Hosted frontend topology and Content-Security-Policy | before any hosted deployment | The app must read the API's CSRF cookie, so the frontend and API must share a host (e.g. a reverse proxy routing `/api`). A CSP needs per-request nonces for Next.js inline scripts (ADR-0011). |
| OD-21 | Token counts LiteLLM estimates for providers that do not report usage (e.g. Ollama) are indistinguishable from reported ones | Phase 7 pricing | Recorded with `reported_via: "litellm"` (ADR-0020); pricing must treat such providers' counts as unverified. |
| OD-20 | Non-superuser schema owner for migrations | before any hosted deployment | Migrations still run as the administrator (`POSTGRES_USER`); applications never connect as it (ADR-0012). |
