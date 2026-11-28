# ADR-0065: Quick checks, and a sandbox marker

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.19

## Context
- **Mistakes that fail in seconds cost full gates.** The full gate (format, lint, mypy, alembic, every test) takes 10–12 minutes. Twice a gate restart was caused by a lint or typing slip that fails in seconds.
- **The planned "fast tier" was measured and dropped.** Skipping the 23 Docker sandbox tests was expected to speed the suite up. Measured alone after the cheaper Docker probe (ADR-0050 amendment), it took 12 min 22 s against 12 min 09 s for everything. Those tests take about 1.5 minutes; the time is in the roughly 1,370 database-backed tests.

## Decision
- **`scripts/quick.ps1 [-Tests]`** checks what changed since HEAD (including untracked files):
  - ruff format and ruff check on the changed backend files, then mypy (incremental, whole project);
  - eslint on the changed frontend files, the typecheck, and `vitest related` for them;
  - with `-Tests`, also the backend unit tests (about 940 tests in about 40 s), stopping at the first failure.
- **The `sandbox` pytest marker** covers the tests that run Docker containers (`test_sandbox.py`, `test_web_ui_checks.py`, and the real-sandbox integration test). `scripts/check.ps1 -NoSandbox` runs the gate without them on a machine without Docker. It is not a speed-up.
- **The rule stays:** the full gate, with every test, runs before each commit. Run only one pytest session at a time: sessions share the test database roles, and a second session made a run take 47 minutes and fail.

## Consequences
- **Slips are caught in seconds,** and unit-level changes are checked in under a minute.
- **The real speed-up is parallel test databases** (one per pytest worker), left for later.
- **New tests that start containers must carry the `sandbox` marker;** `--strict-markers` keeps marker names honest.
