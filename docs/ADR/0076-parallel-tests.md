# ADR-0076: Parallel test runs

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.32
- Amends: ADR-0065 (quick checks)

## Context
- **The full backend gate took 10–15 minutes,** almost all of it in about 1,370 database-backed tests run one after another.
- **Two test sessions corrupted each other.** The test database roles (`agentflow_api_it`, `agentflow_worker_it`) are cluster-wide, so a second session reset the first one's passwords mid-run (one run took 47 minutes and failed).
- **Shared Redis state.** Tests shared Redis database 0 with a running dev stack, whose relay rewrote the heartbeat key that the readiness tests set.

## Decision
- **pytest-xdist** (new dev dependency, `>=3.8`): the gate runs `pytest -n 4` (`scripts/check.ps1`). Four workers stay well under PostgreSQL's 100 connections next to a running dev stack.
- **Each test process is isolated:**
  - its own migrated test database (as before, one per session);
  - its own roles: `agentflow_api_it_<suffix>` and `agentflow_worker_it_<suffix>`, with a random suffix per process;
  - its own logical Redis database: 15, 14, 13, … for workers gw0, gw1, gw2, …, never 0 (dev) or 1 (Celery broker).
- **Test IDs must be the same in every worker** (xdist checks this). Parametrized values are fixed, not `uuid4()` at collection time (two tests changed).
- **Tests that look at shared temp folders use their own.** The sandbox clean-up test sets `tempfile.tempdir`.
- **xdist groups were tried and not used:** with pytest 9.2, xdist 3.8's `--dist loadgroup` did not keep marked tests on one worker. Per-process isolation makes grouping unnecessary.

## Consequences
- **The full gate takes about 4–7 minutes** (measured 4 min 07 s on a quiet machine; 6 min 32 s next to a running dev stack), down from 10–15.
- **Separate test sessions no longer reset each other's roles.** Two sessions without xdist would still share Redis database 15, so run one session at a time anyway.
- **New tests must be safe in parallel:** nothing global beyond their own database, roles, Redis database and temp folders; no random values in parametrization.
