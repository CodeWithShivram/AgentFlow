# Test Execution Report — 2026-11-29

**Build:** commit `2846b4e` (`main`) · **Machine:** Windows 11 Pro, Docker Desktop · **Run by:** automated gates, outputs saved in `evidence/`.

## Summary

| Suite | Result | Evidence |
|---|---|---|
| ruff format --check | PASS (all files formatted) | `evidence/backend-gate.txt` |
| ruff check | PASS (all checks passed) | same |
| mypy (strict) on app, tests, alembic | PASS (no issues in 320 source files) | same |
| alembic check | PASS (no new upgrade operations) | same |
| pytest -n 4 | **1,496 passed, 2 skipped, 0 failed** in 18 min 08 s | `evidence/backend-pytest-junit.xml`, `backend-gate.txt` |
| ESLint (max 0 warnings) | PASS | `evidence/frontend-gate.txt` |
| tsc typecheck | PASS | same |
| Vitest | **226 passed, 0 failed** (33 files) in 78 s | `evidence/frontend-vitest-junit.xml` |
| next build | PASS (compiled successfully) | `evidence/frontend-gate.txt` |
| Playwright end-to-end (Chrome, disposable stack) | **18 passed, 0 failed** in 5.0 min | `evidence/frontend-e2e.txt`, `evidence/frontend-e2e-junit.xml` |
| Dependency scans | pip-audit: no known vulnerabilities (117 packages); npm audit: 7 moderate, all dev-only lint tooling | `evidence/pip-audit.json`, `evidence/npm-audit.json` |
| UI capture against the running stack | 9 screens captured without errors | `../11_User_Documentation/screenshots/` |

## Backend breakdown

| Area | Passed | Skipped |
|---|---|---|
| Unit (`tests/unit`) | 1,015 | 1 |
| Integration (`tests/integration`, PostgreSQL + Redis + Docker) | 481 | 1 |
| **Total** | **1,496** | **2** |

**Skips:** two tests create symbolic links, which this Windows account is not allowed to do. They run in Linux CI.

**Slowest tests** (real Docker sandbox and browser work):
- `test_web_ui_checks::test_the_page_is_stored_as_a_ui_preview_and_packaged` (84 s);
- `test_migrations::test_every_revision_upgrades_and_downgrades_one_step` (63 s);
- `test_react_profile::test_the_starter_project_passes_every_check_with_a_screenshot` (62 s).

## Observations during this and earlier runs
- **Duration varies with machine load:** 8.5 to 18 minutes for the backend suite on this workstation. The 18-minute run here coincided with documentation tooling running.
- **Parallel-run flakiness found and fixed** (2026-11-29, ADR-0076 follow-ups):
  - a role-provisioning deadlock between xdist workers;
  - two tests that counted other workers' sessions or containers.
- **Infrastructure:** one earlier run failed when Docker Desktop stopped mid-run. That was an infrastructure failure, re-run after restarting Docker.
- **End-to-end attempts:** two attempts failed before any test ran. The first because the machine paused for 46 minutes during start-up, so the API never became ready. The second because the shell's working directory was inside the folder the suite deletes on Windows. The third attempt passed 18/18.

## Not executed
| What | Why |
|---|---|
| Code coverage | No coverage tool is configured (pytest-cov / Vitest coverage not installed) |
| Load / performance tests | None exist (planned, Step 8.5) |
| Dependency vulnerability scans in CI | Run manually for this report (see above); not automated in the repository |
| Live model end-to-end (`scripts/live-smoke.ps1`) | Costs money; not run for this report. Real projects were built with Gemini earlier the same day; one example is shown in the user manual |
