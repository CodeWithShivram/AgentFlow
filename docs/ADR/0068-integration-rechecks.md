# ADR-0068: Re-running a completed project's checks

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.23
- Amends: ADR-0051 (integration gate)

## Context
- **Check rules improve.** Flows, the data check and the element picking all changed after projects were verified. People need to see whether an older project still passes today's checks, without starting a change project.
- **A completed project's status and packages must not move.** COMPLETED is terminal (ADR-0009), and a VERIFIED package belongs to the gate's passed commit (ADR-0052).

## Decision
- **`project_integrations.purpose`:** `gate` (the default) or `recheck` (migration 0039, check constraint). The update guard now also freezes `purpose`.
- **Gate readers ignore re-checks:**
  - `integration_job.latest_integration`, used by claims, rework rounds and packaging;
  - the engine's completion rule;
  - progress milestones;
  - the change-project base check.
- **The request:** `POST …/workflows/{id}/integrations/recheck` (MEMBER), only for a COMPLETED software project (409 `RECHECK_NOT_AVAILABLE` otherwise). It writes `project.recheck`.
- **The job reuses the gate's pieces.**
  - `integration_job.claim_recheck` (its own inbox consumer) needs the project COMPLETED and not deleted, refuses while any run is RUNNING, and creates a RUNNING `recheck` row at the workspace's current commit with the planned flows.
  - `execute` and `finish` are shared. `finish` changes status only for RUNNING workflows, so a re-check records its result and screenshot and nothing else.
- **UI:** **Re-run checks** on completed projects; such runs carry a "Re-check" badge, and a passing one says "Re-check passed: …".

## Consequences
- **Older projects can be held to current standards on demand,** and a failing re-check is visible without undoing anything.
- **A failing re-check does not mark the old package as bad.** It is information; a change request is the way to fix it.
