# Software Requirements Specification — AgentFlow

*Version 1.0 · 2026-11-29 · Structure follows IEEE 830/29148 practice. Requirements describe the system as implemented at commit `2846b4e`. Each one names where it is realised or verified.*

## 1. Introduction

### 1.1 Purpose
This document specifies the functional and non-functional requirements of AgentFlow. It is written for developers, reviewers and operators.

### 1.2 Scope
AgentFlow is a self-hosted platform that plans natural-language requests into task graphs, runs them with specialised AI agents, verifies the results, and (for software projects) builds, tests in a sandbox and packages a downloadable codebase.

### 1.3 Definitions

| Term | Meaning |
|---|---|
| Workspace | Tenant boundary owning members, agents, workflows, usage and keys |
| Workflow | One request and its lifecycle (PENDING → … → COMPLETED/FAILED/CANCELLED) |
| Software project | A workflow of kind `SOFTWARE_PROJECT`, built on a stack profile |
| Task | A unit of planned work assigned to one agent version |
| Plan draft | An immutable, versioned proposal of tasks and dependencies |
| Integration gate | The sandboxed run of a stack's checks on the composed project |
| Outbox | Table of pending background dispatches, written in the same transaction as the state change |
| RLS | PostgreSQL row-level security |
| Job (model) | The purpose class of a model call: planning, building, fixing, reviewing |

### 1.4 References
`AGENTFLOW_HANDOFF.txt` (original specification), `docs/ADR/0001–0083`, `IMPLEMENTATION_PLAN.md`, `progress.md`.

## 2. Overall description

### 2.1 Product perspective
A standalone web application: a Next.js browser UI, a FastAPI API, Celery workers, PostgreSQL, Redis, Docker, and external AI model APIs.

### 2.2 User roles

| Role | Capabilities |
|---|---|
| Viewer | Read workflows, projects, reports, analytics, artifacts of the workspace |
| Member | Viewer + create and run workflows/projects, answer clarifications, start previews, request changes, edit planned flows |
| Admin | Member + approve plans, manage agents and model keys, delete projects, request partial packages |
| Owner | Admin + decisions on HIGH-risk agent actions, workspace ownership |
| Platform (system) | Workers and the scheduler: plan, execute, verify, integrate, package, recover |

### 2.3 Operating environment
Windows 11 or Linux; Python 3.12, Node.js 24, Docker Engine; a modern Chromium/Firefox browser.

### 2.4 Constraints
- PostgreSQL is authoritative; Redis is transport only.
- The API never calls a model or the broker.
- Generated code runs only in the sandbox.
- Real model prices are never fetched or invented.

## 3. Functional requirements

| ID | Requirement | Realised in |
|---|---|---|
| **FR-AUTH-1** | Users register and sign in with email and password; passwords are stored with Argon2id. | `services/auth`, `api/v1/auth` |
| FR-AUTH-2 | Sessions use HttpOnly cookies only; refresh tokens rotate and can be revoked; only token hashes are stored. | ADR-0007 |
| FR-AUTH-3 | Unsafe requests require an allowed Origin and a CSRF token matching the CSRF cookie. | `api/deps` |
| FR-AUTH-4 | Authentication endpoints are rate limited; the limiter fails closed. | `core/redis` RateLimiter |
| **FR-WS-1** | Users belong to workspaces with roles OWNER, ADMIN, MEMBER, VIEWER; members can be invited. | `api/v1/workspaces` |
| FR-WS-2 | Non-members receive 404 for any workspace resource. | `workspace_role` |
| **FR-AG-1** | Agents have immutable versions; tools come only from the curated catalog; HIGH-risk tools need OWNER. | ADR-0008 |
| FR-AG-2 | The platform may propose agents only from a fixed template; approval is ADMIN-only and creates an inactive agent. | ADR-0024 |
| **FR-WF-1** | A member creates a workflow from a prompt (idempotent with `Idempotency-Key`). | `POST /workflows` |
| FR-WF-2 | The prompt is analysed; ambiguities become clarifying questions answered by members. | ADR-0014, ADR-0035 |
| FR-WF-3 | Plans are versioned drafts validated for schema and acyclicity; confirming replaces or appends tasks under the workflow lock and revision. | ADR-0015–0017 |
| FR-WF-4 | Status changes go through the central state machine with a permitted actor per edge; each change writes an event. | ADR-0009 |
| FR-WF-5 | Approval-required workflows need an admin to approve the plan. | state machine |
| FR-WF-6 | Workflows can be paused (person, deadline, budget, awaiting decision) and resumed. | ADR-0036, ADR-0040 |
| **FR-EX-1** | Ready tasks are dispatched in priority order up to the workflow's parallel limit. | ADR-0028 |
| FR-EX-2 | Agents receive a platform-built task contract; model output must parse into a typed submission with one claim per acceptance criterion. | ADR-0018 |
| FR-EX-3 | Tools are invoked only through the tool gateway; each call is audited by argument hash. | ADR-0019 |
| FR-EX-4 | Lost attempts and dispatches are recovered by a periodic sweep. | ADR-0029 |
| **FR-VR-1** | Only platform verification completes a task: deterministic checks, then an independent semantic evaluation. | ADR-0030, 0031, trigger 0023 |
| FR-VR-2 | Failed tasks are retried, reassigned once, or escalated to people under a bounded policy. | ADR-0032, 0034 |
| **FR-HI-1** | Agents may request approval for actions; ADMIN (or OWNER) decisions are recorded immutably; unanswered requests expire. | ADR-0035, 0037, 0038 |
| **FR-SP-1** | A software project is planned on a curated stack profile; every task owns a non-overlapping file scope. | ADR-0048 |
| FR-SP-2 | Accepted files are committed to a per-project Git workspace by the platform only. | ADR-0049 |
| FR-SP-3 | When all tasks complete, the stack's checks run in a hardened sandbox; only a PASSED gate completes the project. | ADR-0050, 0051 |
| FR-SP-4 | Failing checks schedule fix tasks for the owners of the failing files (jointly for code and its tests), at most 2 rounds per resume; then the project blocks. | ADR-0056, 0081 |
| FR-SP-5 | A completed project is packaged as a VERIFIED ZIP (tracked files, secret scan, manifest, build report, run guide); admins may request a PARTIAL package. | ADR-0052, 0067 |
| FR-SP-6 | Web projects get headless-browser checks of planned user flows with screenshots. | ADR-0057, 0062, 0074 |
| FR-SP-7 | Members can request changes to a completed project (new linked project) and re-run checks. | ADR-0059, 0068 |
| FR-SP-8 | Members can start a live preview of a web project (isolated, localhost-only, 15-minute expiry, at most 3 per workspace). | ADR-0078 |
| FR-SP-9 | "Build it for me" takes a project from PENDING to RUNNING as the person, stopping for questions, plan errors and failures. | ADR-0077 |
| FR-SP-10 | Projects report why they need a person, including stalls after 15 idle minutes. | ADR-0081 |
| FR-SP-11 | The Projects page shows first-time pass rates and fix rounds per stack. | ADR-0083 |
| **FR-MD-1** | All model calls go through one gateway that records a usage row per attempt. | ADR-0013 |
| FR-MD-2 | Admins manage encrypted workspace model keys (add, order, enable, test, replace, delete); keys are never returned. | ADR-0082 |
| FR-MD-3 | Calls try the workspace's keys in order, resting keys that are rate limited, out of credit, rejected or lack the model; errors that would fail with any key do not fail over. | ADR-0082 |
| FR-MD-4 | A model can be chosen per job (planning, building, fixing, reviewing). | ADR-0083 |
| **FR-OB-1** | Usage is priced from immutable price snapshots; costs carry a basis (actual, estimated, mock); unpriced calls stay NULL. | ADR-0039, 0040 |
| FR-OB-2 | Analytics, metrics, a timeline, a task graph and an execution report are available to viewers. | ADR-0041–0045 |

## 4. Non-functional requirements

| ID | Category | Requirement | Verification |
|---|---|---|---|
| NFR-SEC-1 | Security | Tenant isolation enforced in the database (RLS) in addition to application checks | `test_row_level_security.py` |
| NFR-SEC-2 | Security | Secrets never in logs, error responses or packages; stored keys encrypted (AES-256-GCM) | log redaction, error handler, packaging secret scan, `test_model_keys*.py` |
| NFR-SEC-3 | Security | Generated code has no network, read-only root, non-root user, no capabilities, CPU/memory/PID limits, timeouts | `test_sandbox.py`, `test_preview_sandbox.py` |
| NFR-SEC-4 | Security | Model output is untrusted: delimited prompts, schema validation, no agent text in logs or issues | ADR-0018, 0031 |
| NFR-REL-1 | Reliability | No lost work: transactional outbox, idempotent consumers, recovery sweep | `test_background_*`, `test_recovery*` |
| NFR-REL-2 | Reliability | Transient provider errors are retried; keys fail over | `test_model_keys.py` |
| NFR-REL-3 | Reliability | Concurrent edits are detected (revisions, row locks) | service tests |
| NFR-PERF-1 | Performance | API requests do no slow work (models, sandbox, packaging run in workers) | architecture rule |
| NFR-PERF-2 | Performance | Integration checks have timeouts (default 300 s per check) and resource limits | `SandboxLimits` |
| NFR-MAINT-1 | Maintainability | Strict typing (mypy strict, TS strict), lint, formatted code, schema drift check | CI gates |
| NFR-MAINT-2 | Maintainability | Every architectural decision recorded as an ADR | `docs/ADR` |
| NFR-USE-1 | Usability | Accessible UI: labelled controls, live regions, keyboard-operable dialogs | Testing Library role queries |
| NFR-OBS-1 | Observability | JSON logs with request ids and secret redaction; readiness checks include DB, Redis and the relay heartbeat | `/health/ready` |

No measured performance targets (latency, throughput) have been defined or tested; load testing is planned (Step 8.5).

## 5. External interfaces

| Interface | Description |
|---|---|
| User interface | Next.js web app, 24 routes (projects, workflows, agents, requests, approvals, analytics, settings…) |
| HTTP API | `/api/v1`: 81 paths, 97 operations (`05_API_Documentation`) |
| Model providers | LiteLLM to Gemini, Anthropic, OpenAI and others over HTTPS |
| Docker Engine | CLI for sandbox runs and previews; Compose for PostgreSQL and Redis |
| File system | Artifact storage and project workspaces outside the repository |

## 6. Dependencies
- **Python:** FastAPI, SQLAlchemy, psycopg, Alembic, Celery, redis-py, LangGraph, LiteLLM, PyJWT, argon2-cffi, cryptography.
- **Node:** Next.js, React, TanStack Query, Radix UI, Tailwind, zod.
- **Services:** PostgreSQL 18, Redis 8, Docker.

Exact versions are pinned by `backend/uv.lock` and `frontend/package-lock.json`.

## 7. Acceptance criteria

| ID | Criterion | Evidence (2026-11-29) |
|---|---|---|
| AC-1 | All backend quality gates pass (ruff, mypy, alembic check, pytest) | 1,496 passed, 2 skipped (`08_Testing_And_Quality/evidence/backend-gate.txt`) |
| AC-2 | All frontend gates pass (eslint, tsc, vitest, next build) | `evidence/frontend-gate.txt` |
| AC-3 | A starter React project passes typecheck, tests, build and browser checks in the real sandbox | `test_react_profile.py` |
| AC-4 | Generated code cannot reach the internet or the host from a preview | `test_preview_sandbox.py` |
| AC-5 | A workspace key out of credit rests and the next key serves the call | `test_model_keys_api.py` |
| AC-6 | Non-members cannot read another workspace's rows even with direct SQL as the API role | `test_row_level_security.py` |
| AC-7 | In a real browser, a user describes software, approves the plan and downloads the verified project | Playwright journey 15 passed (`evidence/frontend-e2e.txt`) |
