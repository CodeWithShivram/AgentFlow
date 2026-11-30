# Test Strategy

## Principles (from `CLAUDE.md` and `docs/TESTING.md`)
- **Test the real thing where it matters.** Integration tests run against real PostgreSQL 18 and Redis 8. Sandbox tests run real Docker containers from the production sandbox images.
- **Never call a paid model in automated tests.** The model gateway is exercised with a deterministic mock adapter, and LiteLLM with its offline `mock_response`.
- **Never weaken a test to make it pass.** Never report a check as passed without running it.
- **Tests are isolated per process** (pytest-xdist): each worker gets its own migrated database, its own random-suffixed database roles and its own Redis database (ADR-0076).
- **Platform rules are pure functions where possible** (plan validation, scheduling order, rework policy, attention reasons, fix groups, build quality) and are unit-tested exhaustively.

## Levels

| Level | Tooling | Scope | Count (2026-11-29) |
|---|---|---|---|
| Unit (backend) | pytest | Pure rules, schemas, state machine, adapters, crypto, settings | 1,016 (1,015 passed, 1 skipped) |
| Integration (backend) | pytest + PostgreSQL + Redis | API through HTTP (TestClient), services, RLS, migrations, worker jobs, outbox/relay, recovery | 482 (481 passed, 1 skipped) |
| Sandbox (backend, subset of integration) | pytest `@pytest.mark.sandbox` + Docker | Real checks in the sandbox images, headless-browser flows, previews, network isolation | 5 test modules |
| Frontend unit/component | Vitest + Testing Library (jsdom) | Components, hooks, API client, page views (Strict Mode where relevant) | 226 passed |
| End-to-end | Playwright (Chrome) | Real browser against a disposable full stack | 18 passed |
| Static | ruff, mypy (strict), ESLint, tsc, `alembic check` | Style, types, schema drift | all clean |
| Live smoke (manual, costs money) | `scripts/live-smoke.ps1` | One real model run end to end | not part of this run |

## API testing
API behaviour is tested through FastAPI's TestClient with the real middleware: cookies, CSRF and Origin checks, role checks (403/404), validation (422) and the error shape (`test_*_api.py`, `test_web_security.py`, `test_auth_api.py`).

## Database testing
- **Migrations:** every revision upgrades and downgrades one step; a full rollback and re-apply produces an identical schema; data-preserving backfills (`test_migrations.py`).
- **RLS:** enabled and forced on exactly the workspace tables; cross-workspace reads return nothing, even with direct SQL as the API role (`test_row_level_security.py`).
- **Constraints and triggers:** append-only history, completion guard.

## Security testing
- **Automated security behaviour tests:** CSRF/Origin, cookie flags, token rotation and reuse detection, rate limits, RLS, secret redaction, packaging secret scan, sandbox isolation (no network; host unreachable from previews), key encryption binding, and validation errors never echoing input.
- **Dependency scans:** run manually for this report (pip-audit, npm audit); not automated in CI.
- **Not performed:** penetration testing or a formal audit (see `../09_Security/SECURITY_ASSESSMENT.md`).

## Performance testing
Not performed. There are no load or performance tests; this is planned as Step 8.5. The only timing data available is test durations (the slowest tests are listed in `evidence/backend-gate.txt`).

## End-to-end testing
- **Generated apps:** an end-to-end check runs on every software project (headless Chromium in the sandbox runs the planned user flows).
- **AgentFlow's own UI:** a Playwright suite (`frontend/e2e/`) runs 18 journeys in Chrome against a disposable stack: its own database `agentflow_e2e`, API :8011, worker and Beat on separate Redis databases, and a production web build on :3100. The journeys cover registration, sessions and refresh, navigation (including mobile), agents and proposals, viewer permissions and revision conflicts, workflows (budgets, planning, approval, execution, pre-assignment), requests and pauses, and a full software project to a downloaded verified ZIP. Run with `npm run test:e2e` or `scripts/check.ps1 -E2E`; it is not in CI.

## Entry and exit criteria
- **Entry:** the stack is installed, PostgreSQL and Redis are running, and the sandbox images are built (sandbox tests are skipped otherwise).
- **Exit:** every gate passes (`scripts/check.ps1`); CI runs the same gates on Linux.
