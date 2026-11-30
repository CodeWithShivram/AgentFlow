# AgentFlow — Final Project Report

*Version 1.0 · 2026-11-29 · Repository `CodeWithShivram/AgentFlow`, commit `2846b4e`. All figures were measured on that commit; nothing is projected.*

## 1. Executive summary

AgentFlow is a self-hosted platform that turns a single natural-language request into planned, executed and independently verified work by specialised AI agents. Its flagship capability generates **software projects**: from one prompt, AgentFlow:
1. plans the project as a task graph;
2. has agents write the code into a per-project Git repository;
3. runs the stack's real checks in an isolated Docker sandbox;
4. fixes failures automatically within bounds;
5. packages a verified, secret-scanned ZIP, which can be previewed live.

The system is a modular monolith (FastAPI API, Celery workers, Next.js frontend) on PostgreSQL with row-level security. On 2026-11-29, all quality gates passed: 1,496 backend tests (2 skipped), 226 frontend tests, 18 browser end-to-end journeys, strict type checks, lint, schema drift and production build.

It is production-quality for single-host use but **not yet ready for hosted multi-user deployment**. A security review, load tests, backups and three open hosting decisions remain.

## 2. Introduction

The project began from a written specification (`AGENTFLOW_HANDOFF.txt`) and was delivered in 85 numbered steps between 2026-11-07 and 2026-11-29, with 97 commits. Every design decision is recorded as one of 83 architecture decision records (ADRs).

## 3. Problem statement

A single AI model call is not a dependable way to finish real work. It lacks structure, independent verification, a safety boundary for generated code, human oversight, cost control and resilience to provider limits (see `01_Project_Overview/PROBLEM_STATEMENT.md`).

## 4. Objectives

1. Plan requests as validated task graphs.
2. Execute them with specialised agents.
3. Accept only platform-verified results.
4. Keep people in control.
5. Account for every model call.
6. Generate sandbox-tested software.
7. Isolate tenants in the database.
8. Support workspace model keys with failover.

Status per objective: `01_Project_Overview/OBJECTIVES.md`. Objectives 1–9 are achieved; hosted readiness (OBJ-10) is not.

## 5. Existing solution analysis

| Approach | Strength | Gap AgentFlow addresses |
|---|---|---|
| Chat assistants / single-shot code generation | Fast, flexible | No plan, no independent verification, code runs wherever the user pastes it |
| Agent frameworks (libraries) | Building blocks for agents | Leave persistence, tenancy, approvals, cost accounting, sandboxing and UI to the integrator |
| AI coding IDE agents | Strong in-editor help | Bound to one developer's machine and repository; no multi-user approval and audit model |

*This is a qualitative positioning based on publicly described capabilities, not a benchmark.* AgentFlow's contribution is the platform around the models: verification owned by the system, durable state and history, isolation, and human control.

## 6. Proposed solution

![High-level architecture](../03_System_Architecture/diagrams/png/02_high_level_architecture.png)

A **modular monolith**:
- **API:** a FastAPI process validates requests, enforces roles and writes state and outbox rows, but never calls models or the broker.
- **Workers:** Celery workers perform every slow or risky job.
- **Data:** PostgreSQL is the single source of truth; Redis is transport.
- **Generated code** runs only in hardened Docker containers.

## 7. Requirements

`02_Requirements/SRS.md` defines 38 functional requirements (FR-AUTH, FR-WS, FR-AG, FR-WF, FR-EX, FR-VR, FR-HI, FR-SP, FR-MD, FR-OB) and 13 non-functional ones (security, reliability, performance, maintainability, usability, observability), each traced to its implementation or test.

## 8. Architecture

![System context](../03_System_Architecture/diagrams/png/01_system_context.png)

Key patterns:
- central state machine with an actor per edge;
- transactional outbox with idempotent consumers;
- claim → work → finish jobs;
- append-only event history;
- ports and adapters for model providers;
- LangGraph limited to orchestration decisions;
- RLS as a second security layer.

Details: `03_System_Architecture/HLD.md`.

## 9. Technology stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2.1, Alembic, Celery 5.7, LangGraph, LiteLLM, cryptography |
| Data | PostgreSQL 18.6 (RLS), Redis 8.10 |
| Frontend | Next.js 16, React 19, TypeScript strict, Tailwind CSS 4, Radix UI, TanStack Query |
| Execution | Docker sandbox images (Python, FastAPI + Playwright/Chromium, Node/TypeScript, React/Vite) |
| Quality and CI | ruff, mypy strict, pytest-xdist, Vitest, ESLint, GitHub Actions |

## 10. System design

![Project lifecycle](../03_System_Architecture/diagrams/png/14_project_lifecycle.png)

![Build sequence](../03_System_Architecture/diagrams/png/06a_sequence_project_build.png)

Important algorithms (`04_Technical_Design/LLD.md`):
- plan validation (schema + DAG + scope rules);
- limit-aware scheduling;
- versioned agent selection;
- bounded rework;
- fix attribution with joint fixes;
- progress weighted by verified effort;
- attention and stall detection;
- the model gateway with job routing, encrypted keys and failover.

## 11. Database design

37 tables in 45 reviewed migrations. Every workspace table has RLS policies; composite foreign keys prevent cross-workspace references; history tables are append-only; check constraints encode state rules; a trigger guards task completion. Full reference: `06_Database_Design/DATABASE_DESIGN.md`.

![ER diagram](../03_System_Architecture/diagrams/png/10_entity_relationship.png)

## 12. Implementation

| Measure | Value |
|---|---|
| Backend application code | ≈28.5k lines (`backend/app`) |
| Backend tests | ≈23.7k lines, 1,498 tests |
| Frontend | ≈22.8k lines, 24 routes, 226 tests |
| API | 81 paths, 97 operations (`05_API_Documentation`) |
| ADRs | 83 |

Notable implementation work in the final stage:
- live previews on isolated networks;
- a React stack with browser checks;
- encrypted workspace model keys with failover and per-job models;
- joint fixes and attention reasons;
- a build-quality panel.

## 13. Application screenshots

Captured from a running instance on 2026-11-29 (`11_User_Documentation/screenshots`).

![Projects](../11_User_Documentation/screenshots/03-projects.png)

![Project page](../11_User_Documentation/screenshots/05-project-page.png)

![Model providers](../11_User_Documentation/screenshots/07-settings-model-providers.png)

A React tip calculator generated, tested and screenshotted by AgentFlow itself (its browser check after running a planned user flow):

![Generated app](../11_User_Documentation/screenshots/generated-tip-calculator-flow-1.png)

## 14. Testing and results

| Gate | Result (2026-11-29) |
|---|---|
| ruff format / ruff check / mypy strict / alembic check | Pass / pass / pass (320 files) / pass |
| Backend pytest (unit + integration + real-Docker sandbox) | **1,496 passed, 2 skipped** (symlink privilege on Windows) |
| ESLint / tsc / Vitest / next build | Pass / pass / **226 passed** / pass |
| Playwright end-to-end (18 journeys, real browser, disposable stack) | **18 passed**, including prompt → approved plan → downloaded verified ZIP |
| Dependency scans | pip-audit: no known vulnerabilities (117 packages); npm audit: 7 moderate, all in dev-only lint tooling |

**Not measured:** code coverage, performance and load, penetration testing. See `08_Testing_And_Quality/`.

## 15. Security

Argon2id passwords; cookie-only tokens with rotation and reuse detection; CSRF and Origin checks; fail-closed rate limits; roles plus PostgreSQL RLS; AES-256-GCM encryption of model keys; secret redaction; secret-scanned packages; and a hardened sandbox with isolated previews. A lightweight STRIDE threat model with residual risks is in `09_Security/SECURITY_ASSESSMENT.md`. **No formal audit has been performed.**

## 16. Deployment

Today: a single host with `scripts/dev.ps1 up` (Docker Compose for PostgreSQL and Redis, plus the API, worker, Beat and web processes). CI on GitHub Actions. A production design (reverse proxy with TLS on one host name, backups, monitoring) is outlined in `10_Deployment_And_DevOps/` but is not implemented.

![Deployment](../03_System_Architecture/diagrams/png/11_deployment.png)

## 17. Limitations

- Hosting prerequisites are open (OD-14, OD-19, OD-20; Steps 8.5–8.7).
- The sandbox uses Docker isolation only.
- Previews are reachable from the host only.
- Costs need operator-supplied prices.
- Developer scripts are Windows-first.
- No coverage or load testing.
- No license file.

## 18. Future enhancements

- Security review and load tests.
- Backups and runbooks.
- Production deployment design.
- A license.
- Plan approval on the project page.
- A code browser.
- Push to GitHub.
- Per-key spending limits and master-key rotation.
- Coverage and dependency audits in CI.
- Running the end-to-end suite in CI.

## 19. Conclusion

AgentFlow shows that dependable AI-driven work depends mostly on the platform around the model: durable state, explicit lifecycle rules, verification the agent cannot bypass, isolation for generated code, human control, and honest accounting. The system delivers this for single-host use, with an unusually complete test suite and decision record. The remaining work, hardening for hosted use, is clearly scoped.

## 20. References

1. `AGENTFLOW_HANDOFF.txt`: original specification.
2. `docs/ADR/0001–0083`: architecture decision records.
3. `IMPLEMENTATION_PLAN.md`, `progress.md`: step plan and log.
4. FastAPI: https://fastapi.tiangolo.com · SQLAlchemy: https://www.sqlalchemy.org · Celery: https://docs.celeryq.dev
5. PostgreSQL row-level security: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
6. LangGraph: https://langchain-ai.github.io/langgraph/ · LiteLLM: https://docs.litellm.ai
7. OWASP Top 10 (2021): https://owasp.org/Top10/
8. IEEE 29148 (requirements engineering), C4 and UML notations for diagrams.
