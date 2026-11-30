# CI/CD Documentation

![CI/CD pipeline](../03_System_Architecture/diagrams/png/13_cicd_pipeline.png)

## Continuous integration (GitHub Actions)

| Workflow | Triggers | Runner | Steps |
|---|---|---|---|
| `.github/workflows/backend-ci.yml` | push to `main` and pull requests touching `backend/**` or the workflow | `ubuntu-latest`, 30 min timeout | Services: PostgreSQL 18.6 (CI-only password), Redis. `uv sync --locked` → ruff format --check → ruff check → mypy → migrate, seed, load prices, provision roles → `alembic check` → build the sandbox images (python-3.12, node-24-typescript, python-3.12-web, node-24-react) → `pytest -n 4` |
| `.github/workflows/frontend-ci.yml` | push to `main` and pull requests touching `frontend/**` or the workflow | `ubuntu-latest` | `npm ci` → lint → typecheck → `npm test` → `npm run build` |

Permissions are read-only (`contents: read`). Actions are pinned (`actions/checkout@v7`, `actions/setup-node@v7`, `astral-sh/setup-uv@v10.3.3`).

**Gaps:**
- changes only under `infrastructure/sandbox/` do not trigger backend CI;
- CI runs no coverage, dependency audit or release steps.

## Local equivalent
- `scripts/quick.ps1 [-Tests]`: changed-file checks before a commit.
- `scripts/check.ps1`: all gates, matching CI.

## Continuous delivery
None. There is no deployment workflow, environment promotion or container registry. Releases are manual and recorded in `CHANGELOG.md`.

## Recommended additions
1. Run `pip-audit` and `npm audit --omit=dev` on a schedule.
2. Add coverage reports (pytest-cov, `vitest --coverage`).
3. Trigger backend CI on `infrastructure/sandbox/**` as well.
4. Tag releases from `CHANGELOG.md` versions.
