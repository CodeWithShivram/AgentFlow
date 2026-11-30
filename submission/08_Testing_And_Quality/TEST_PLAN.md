# Test Plan — Submission Run (2026-11-29)

| Item | Detail |
|---|---|
| Build under test | Commit `2846b4e` on `main` (clean tree; documentation files added afterwards do not affect code) |
| Environment | Windows 11 Pro, Python 3.12 (uv), Node 24, Docker Desktop (PostgreSQL 18.6, Redis 8.10.3), sandbox images rebuilt 2026-11-29 |
| Responsible | Automated gates, run by the documentation engineer |

## Scope

| # | Suite | Command | Evidence |
|---|---|---|---|
| 1 | Backend formatting | `uv run ruff format --check .` | `evidence/backend-gate.txt` |
| 2 | Backend lint | `uv run ruff check .` | same |
| 3 | Backend types | `uv run mypy app tests alembic` | same |
| 4 | Migration drift | `uv run alembic check` | same |
| 5 | Backend tests (unit + integration + sandbox) | `uv run pytest -n 4 --junitxml=…` | `evidence/backend-pytest-junit.xml` |
| 6 | Frontend lint | `npm run lint` | `evidence/frontend-gate.txt` |
| 7 | Frontend types | `npm run typecheck` | same |
| 8 | Frontend tests | `npx vitest run --reporter=junit` | `evidence/frontend-vitest-junit.xml` |
| 9 | Frontend build | `npm run build` | `evidence/frontend-gate.txt` |
| 10 | End-to-end journeys | `npx playwright test --reporter=list,junit` | `evidence/frontend-e2e.txt`, `evidence/frontend-e2e-junit.xml` |
| 11 | Dependency scans | `pip-audit` on the locked production requirements; `npm audit` | `evidence/pip-audit.json`, `evidence/npm-audit.json` |
| 12 | UI screenshots | headless Edge script against the running stack | `../11_User_Documentation/screenshots/` |

## Out of scope for this run
- Live model calls (they cost money; covered by `scripts/live-smoke.ps1` when run manually).
- Load and performance testing, penetration testing, coverage measurement: none is configured in the repository.

## Pass criteria
All suites 1–11 pass, with skips and advisories explained.
