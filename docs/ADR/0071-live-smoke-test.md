# ADR-0071: A one-command live smoke test

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.26

## Context
- **Live runs were the real proof, but hand-built.** The mock model cannot show whether starter files, flows, sample data or retries help with a real model. Every live run so far used a one-off driver script, and the results were hard to compare.

## Decision
- **`scripts/live-smoke.ps1 [-Prompt "..."] [-ApiPort 8010]`** checks that the running stack (`dev.ps1 up`) is ready, then runs `scripts/live_smoke.py` with the backend's environment.
- **What it does:** it registers a throwaway user and creates a software project from a fixed prompt (a small SQLite to-do website). It plans, confirms (stopping at plan errors), approves and starts the project through the public API, the same steps as "Build it for me", and follows it to the end.
- **What it prints:**
  - outcome and minutes;
  - first-gate result, gate runs and fix rounds;
  - planned flows, and flows run by the last gate;
  - the package label;
  - model calls and tokens from the analytics API;
  - the failing check's output when the last gate failed.

  It exits 0 only for COMPLETED with a VERIFIED package. It prints no secrets.
- **It is not part of the gate.** It costs real model calls; run it after changes to planning, checks, agents or models.

## Consequences
- **Improvements become measurable and comparable** across runs (for example, first-gate pass rate before and after a change).
- **Each run leaves a project under a throwaway user** in the database. Delete it, or leave it for inspection.
