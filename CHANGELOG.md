# Changelog

All notable changes to AgentFlow. Versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased] — since 0.2.0 (2026-11-26 → 2026-11-29)

### Added
- **Web UI projects:**
  - a FastAPI + HTML profile with static checks and a headless-browser check ([ADR-0057](docs/ADR/0057-web-ui-projects.md));
  - planned user flows ([ADR-0062](docs/ADR/0062-browser-flow-checks.md)) and flow screenshots ([ADR-0074](docs/ADR/0074-flow-screenshots.md)).
- **Integration fix rounds:** bounded automatic fixes for failing checks ([ADR-0056](docs/ADR/0056-integration-rework.md)), joint fixes for code and its tests, and attention reasons including stall detection ([ADR-0081](docs/ADR/0081-joint-fixes-and-attention.md)).
- **Completed projects:**
  - deleting projects ([ADR-0058](docs/ADR/0058-deleting-workflows.md));
  - change requests ([ADR-0059](docs/ADR/0059-change-projects.md)) with version change lists ([ADR-0069](docs/ADR/0069-version-changes.md));
  - re-checks ([ADR-0068](docs/ADR/0068-integration-rechecks.md)).
- **Generated code quality:** sample data ([ADR-0060](docs/ADR/0060-sample-data.md)), starter files ([ADR-0061](docs/ADR/0061-starter-files.md)), run guides ([ADR-0067](docs/ADR/0067-run-guide.md)).
- **Build it for me**, server-side ([ADR-0077](docs/ADR/0077-server-side-autopilot.md)).
- **Live preview** of generated web apps on an isolated network ([ADR-0078](docs/ADR/0078-live-preview.md)).
- **React website stack** `node-24-react` ([ADR-0079](docs/ADR/0079-react-website-profile.md)).
- **Workspace model keys:** encrypted, ordered failover, per-key tracking ([ADR-0082](docs/ADR/0082-workspace-model-keys.md)), models per job and a build-quality panel ([ADR-0083](docs/ADR/0083-per-job-models-and-build-quality.md)).
- **Tooling:** model retry and fallback ([ADR-0066](docs/ADR/0066-model-retry-and-fallback.md)); the developer stack script ([ADR-0064](docs/ADR/0064-dev-stack-script.md)); parallel test runs ([ADR-0076](docs/ADR/0076-parallel-tests.md)).

### Fixed
- The fallback model reused the main model's key, and its calls were recorded under the main model's provider (ADR-0082).



AgentFlow now turns one natural-language prompt into a planned, agent-built, sandbox-verified software project that members download as a ZIP. Phases 2–8.2 (planning, specialised agents, orchestration, verification, human intervention, observability and analytics) were completed after 0.1.0. Phase 9 adds software project generation.

### Added (Phase 9)
- **Artifact storage** ([ADR-0047](docs/ADR/0047-artifact-storage.md)):
  - local, checksummed, workspace-scoped storage;
  - downloads verified against the stored checksum.
- **Software project workflows** ([ADR-0048](docs/ADR/0048-software-project-plans.md)):
  - curated stack profiles;
  - plan schema v2 with per-task file ownership and effort.
- **Project workspaces** ([ADR-0049](docs/ADR/0049-project-workspaces.md)):
  - the platform commits accepted, in-scope agent proposals to a hardened per-project Git repository;
  - contract v4 gives tasks their scope and their dependencies' files.
- **Docker sandbox** ([ADR-0050](docs/ADR/0050-docker-sandbox.md)):
  - offline, read-only, non-root, resource-limited containers from pinned, locally built images;
  - fails closed when it cannot run.
- **Integration gate** ([ADR-0051](docs/ADR/0051-integration-gate.md)): a project completes only after its checks pass on the composed tree.
- **Deliverable packaging** ([ADR-0052](docs/ADR/0052-deliverable-packaging.md)):
  - a reproducible ZIP with a build report and a SHA-256 manifest;
  - a secret scan and a denylist;
  - VERIFIED or explicitly PARTIAL packages.
- **Projects UI** ([ADR-0053](docs/ADR/0053-project-progress-and-ux.md)):
  - a one-prompt project creation form;
  - effort-weighted, verified-only progress;
  - a time-remaining range with confidence;
  - integration runs and downloads.
- **Automatic pre-assignment** ([ADR-0054](docs/ADR/0054-automatic-pre-assignment.md)): software project tasks are pre-assigned to the top-ranked eligible agent when the plan is confirmed.

### Known limitations
- **Mock-provider verification only.** The live model path has been exercised only offline. Real providers need prices in `app/llm/pricing.json`.
- **No automatic targeted rework.** A failed integration blocks the project for a person to retry or replan.
- **Two stack profiles** (`python-3.12`, `node-24-typescript`). Plan approval still uses the workflow controls.
- **Before any hosted deployment:** OD-14, OD-19 and OD-20 must be settled, and the sandbox hardened (gVisor or rootless Docker) per ADR-0050.

## [0.1.0] — 2026-11-12 — Phase 1: Foundation

The first release: the platform's foundation, end to end. People can register, work in shared workspaces, manage agents, plan workflows as task graphs, and watch tasks run in the background. A **mock agent** executes the tasks: there is no LLM call yet, and that arrives in Phase 2.

### Added
- **Accounts and workspaces** ([ADR-0007](docs/ADR/0007-authentication-sessions-and-rbac.md)):
  - registration with a personal workspace; login, logout and session restore;
  - Argon2id passwords;
  - JWT access tokens and rotating refresh tokens, carried only in HttpOnly cookies, with reuse detection;
  - CSRF tokens and Origin checks;
  - rate limits that fail closed;
  - roles Owner, Admin, Member and Viewer; one-time invitation codes.
- **Tenant isolation in the database** ([ADR-0012](docs/ADR/0012-row-level-security.md)):
  - PostgreSQL row-level security on every workspace-owned table;
  - the API connects as a restricted role, scoped per transaction to the signed-in user.
- **Agent registry** ([ADR-0008](docs/ADR/0008-agent-registry-and-versioning.md)):
  - six built-in specialists;
  - workspace agents with editable drafts and immutable published versions; activation;
  - agent proposals with an independent review;
  - a tool and capability catalog with risk levels.
- **Workflows and tasks** ([ADR-0009](docs/ADR/0009-workflow-and-task-lifecycle.md)):
  - 10 workflow statuses and 14 task statuses, enforced by one transition engine;
  - plan approval; dependencies with cycle detection; agent assignment pinned to a version;
  - optimistic concurrency (`revision`);
  - a budget limit with currency;
  - an append-only event history; idempotent workflow creation.
- **Background execution** ([ADR-0010](docs/ADR/0010-background-execution-outbox-and-workers.md)):
  - Celery workers fed by a transactional outbox;
  - at-least-once delivery with deduplication;
  - a recorded history of every task attempt; bounded retries; hourly cleanup.
- **Web application** ([ADR-0011](docs/ADR/0011-frontend-application-architecture.md)):
  - a responsive dashboard, light and dark themes;
  - workflow planning with a dependency view, lifecycle actions and live monitoring (polling);
  - agents, versions and proposals; members and invitations;
  - accessible forms and dialogs.
- **Quality:**
  - 739 backend tests against real PostgreSQL and Redis;
  - 77 frontend unit and component tests;
  - 11 Playwright journeys against the real stack;
  - GitHub Actions workflows `backend-ci` and `frontend-ci`.

### Upgrade and setup notes
- **New required setting.** `API_DB_PASSWORD` must be set (see `.env.example`). After migrating, run `uv run python -m app.db.roles provision` to create the restricted API and worker roles; re-run it after every migration.
- **Administrator only.** `POSTGRES_USER` is now used only for migrations, seeding and provisioning.

### Known limitations
- **Mock agent.** Agents do not call a model yet. Tasks end at `SUBMITTED`; verification arrives in Phase 5.
- **Not measured yet.** Spend, token usage and notifications are not measured, and the UI says so.
- **Missing endpoints.** Member role changes, workspace rename and password change have no API endpoint yet. They are listed with proposed endpoints in `IMPLEMENTATION_PLAN.md`.
- **Before any hosted deployment:**
  - serve the frontend and API from one host (OD-19);
  - add a Content-Security-Policy (OD-19);
  - handle trusted proxy IPs (OD-14);
  - use a non-superuser schema owner (OD-20).
- **CI not yet run.** The GitHub Actions workflows were validated locally but have not run on GitHub yet: nothing has been pushed.
