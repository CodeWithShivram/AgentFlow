# High-Level Design — AgentFlow

*Version 1.0 · 2026-11-29 · Describes the implementation at commit `2846b4e`. Design rationale lives in the ADRs referenced throughout.*

## 1. System context

![System context](diagrams/png/01_system_context.png)

AgentFlow serves people in a browser, calls external AI model providers over HTTPS, and uses a local Docker Engine for its database, broker, code sandbox and previews. CI runs on GitHub Actions.

## 2. System architecture

![High-level architecture](diagrams/png/02_high_level_architecture.png)

AgentFlow is a **modular monolith**: one backend codebase deployed as three kinds of process, plus a separate frontend.

| Process | Technology | Responsibility |
|---|---|---|
| Web | Next.js 16 (App Router), React 19 | UI; calls the API with cookies and CSRF |
| API | FastAPI on uvicorn (async) | HTTP validation, authentication, authorisation, services and transactions; writes outbox rows; runs the autopilot loop |
| Worker | Celery (Redis broker) | All slow or risky work: model calls, verification, sandbox checks, packaging, previews, purges |
| Beat | Celery Beat | Periodic jobs: outbox relay, recovery sweep, preview expiry, hourly clean-up |
| PostgreSQL 18 | | Single source of truth; RLS; outbox and inbox; append-only history |
| Redis 8 | | Broker, rate-limit counters, heartbeats (no authoritative state) |

## 3. Architectural patterns

| Pattern | Where | Why (ADR) |
|---|---|---|
| Modular monolith | Whole backend | One deployable unit; clear package boundaries (handoff §3) |
| Layered architecture | routes → services → repositories → models | Routes validate HTTP; services own rules and transactions (CLAUDE.md) |
| Central state machine | `workflows/state_machine.py`, `engine.py` | Every status change is validated, locked and evented (ADR-0009) |
| Transactional outbox + idempotent inbox | `execution/outbox.py`, `relay.py` | Dispatch never lost or duplicated in effect (ADR-0010, 0027) |
| Claim → work outside a transaction → finish | Planning, verification, integration and preview jobs | Long work never holds locks; superseded results change nothing (ADR-0014) |
| Event history (append-only) | `workflow_events` | Audit and timeline (ADR-0042) |
| Ports and adapters | `ModelGateway` with `ModelAdapter` and `KeyStore` | Swap providers; offline tests (ADR-0013, 0082) |
| Graph orchestration | LangGraph, decisions only | Reassess workflows; nodes never act directly (ADR-0025) |
| Sandbox | Docker | Untrusted code isolation (ADR-0050) |

## 4. Component responsibilities

![Components](diagrams/png/03_component_diagram.png)

| Package | Responsibility |
|---|---|
| `api/v1` | 11 routers: auth, workspaces, agents, workflows, projects, interventions, analytics, artifacts, pricing, model keys, health |
| `services` | Business rules: workflows, tasks, transitions, projects, previews, model keys, autopilot, attention, analytics, metrics, costs, report, build quality |
| `workflows` | State machine and engine: transitions, scheduling, outbox requests, reconciliation |
| `planning` | Prompt analysis, plan generation and change plans; pure schema and DAG validation |
| `agents` | Agent catalog, configurations, task contract, specialist runtimes |
| `execution` | Outbox, relay, runner (attempt guard), recovery, clean-up |
| `verification` | Deterministic checks, semantic evaluation, rework policy |
| `projects` | Stack profiles, starter files, Git workspaces, apply, integration, rework, packaging, previews, purge |
| `sandbox` | Docker runner, leftover sweep, live-preview runner |
| `llm` | Gateway, LiteLLM adapter, mock, key encryption and store, pricing, costing |
| `orchestration` | LangGraph assessment graph with Postgres checkpoints |
| `core`, `db` | Settings, errors, logging/redaction, request ids, Redis; engines, sessions, role provisioning |

## 5. Communication

| From → to | Protocol |
|---|---|
| Browser → Web | HTTPS/HTTP (local: http://localhost:3000) |
| Browser/Web → API | JSON over HTTP with cookies (`/api/v1`, port 8010), CORS for allowed origins only |
| API → PostgreSQL | psycopg 3 async; per-transaction `app.user_id` for RLS |
| Worker → PostgreSQL | psycopg 3 sync as the restricted worker role |
| Relay → Redis → Worker | Celery messages carrying identifiers only |
| Worker → model providers | HTTPS through LiteLLM |
| Worker → Docker | Docker CLI (sandbox runs, previews) |

## 6. Data flow

![DFD level 1](diagrams/png/09_dfd_level1.png)

A prompt becomes a workflow row. Analysis and planning produce plan drafts. Confirmation creates tasks. Execution creates attempts, submissions and usage rows. Verification produces results. Apply writes files to Git. Integration produces gate runs. Packaging produces artifacts. Every step writes events in the same transaction as the state change.

## 7. Critical workflow

![Project lifecycle](diagrams/png/14_project_lifecycle.png)

![Integration gate](diagrams/png/07_activity_integration_gate.png)

## 8. Authentication and authorisation

![Auth flow](diagrams/png/12_auth_flow.png)

- **Authentication:** cookie-only JWT access tokens with rotating refresh tokens (hash stored), CSRF double-submit, Origin checks, and rate limiting that fails closed.
- **Authorisation:** a `workspace_role(minimum)` dependency on every workspace route returns 404 to non-members. PostgreSQL RLS is a second, independent layer.

## 9. Security boundaries

| Boundary | Control |
|---|---|
| Browser ↔ API | CSRF, Origin, HttpOnly cookies, CORS allow-list |
| Tenant ↔ tenant | Role checks + RLS policies on every workspace table |
| API ↔ worker | The API never calls models, the broker or Docker; only outbox rows cross |
| Platform ↔ model | Prompts inside delimiters, no platform ids; output schema-validated and treated as untrusted |
| Platform ↔ generated code | Docker sandbox (no network, read-only, non-root, no capabilities, limits); previews on an internal network behind a platform-only relay on 127.0.0.1 |
| Data at rest | Model keys AES-256-GCM; token hashes; Argon2id passwords |

## 10. Scalability considerations

- **The API is stateless** apart from cookies, so several API processes can run; the autopilot loop is safe to run in several (revision conflicts are retried).
- **Workers scale horizontally** on Linux (Celery prefork); on Windows the solo pool runs one job per worker.
- **Scheduling caps** per-workflow parallelism; there is no workspace-wide cap.
- **Measurement:** no load testing has been done (Step 8.5).

## 11. Reliability considerations

- **Delivery:** the outbox relay retries with backoff. Permanent failures fail at once. Consumers are idempotent through `inbox_messages`.
- **Recovery:** the sweep closes lost attempts (bounded retries), resends unclaimed dispatches and fails interrupted planning. Readiness checks include the relay heartbeat.
- **Models:** transient provider errors are retried, then fall back to another model or the next workspace key.
- **History:** append-only events and immutable plans, prices and decisions.

## 12. Deployment architecture

![Deployment](diagrams/png/11_deployment.png)

Currently a single host: `scripts/dev.ps1 up` starts Docker Compose (PostgreSQL, Redis), applies migrations, provisions roles, seeds agents and prices, then starts the API, worker, Beat and web app. Production deployment is designed in Step 8.7 (not started); see `10_Deployment_And_DevOps`.
