# ADR-0077: Server-side "Build it for me"

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.33
- Supersedes: ADR-0063 (the client-side autopilot, which needed the page open)

## Context
- **The client-side autopilot stopped when the tab closed.** It ran in the browser (ADR-0063), but builds take minutes and people close tabs.
- **It must act exactly as the person.** The same authorization, revisions, events and audit apply; only admins may approve a plan.
- **A worker version would need broad new rights.** Running the steps in a Celery worker would need sync copies of the plan-confirmation services and much wider worker database privileges (tasks, dependencies, selections, interventions).

## Decision
- **Columns:** `workflows.autopilot_user_id` (the person it acts as while on) and `autopilot_stop_reason` (a fixed code: DONE, USER, QUESTIONS, PLANNING_FAILED, PLAN_ERRORS, STEP_FAILED). Events `AUTOPILOT_STARTED` and `AUTOPILOT_STOPPED` (migration 0042).
- **Routes:** `POST …/workflows/{id}/autopilot` (MEMBER; a software project in PENDING, PLANNING, AWAITING_APPROVAL or READY; else 409 `AUTOPILOT_NOT_AVAILABLE`) and `DELETE …/autopilot` (stop, reason USER).
- **A loop in the API process** (`app/services/autopilot.py`, started in the app's lifespan, every `AUTOPILOT_POLL_SECONDS`, default 3; 0 turns it off). It reads `public.autopilot_work(limit)`: a `SECURITY DEFINER` function executable only by the API's tenant group, which lists projects with the autopilot on whose person is still a workspace member. The loop has no user yet when it looks for work. For each project it:
  1. opens a session scoped to that person (`set_session_user`, so row-level security applies);
  2. re-checks their membership and role (`authorize_workspace`);
  3. takes at most one step (`next_step`, pure) through the existing services, which take the workflow lock and revision.
- **The steps:** PENDING → PLANNING. Wait for planning. Confirm the latest draft (`preview_plan_draft`; errors stop it; warnings accepted). Send it for approval. An **admin's** autopilot approves; a **member's** waits until someone approves, then continues. READY → RUNNING, then it stops with DONE.
- **When it stops:** failed planning, the planner's questions, plan errors, and unexpected step errors. A lost race (revision conflict) is retried on the next tick, so several API processes can run the loop safely.
- **UI:** **Build it for me** starts it on the server. While on, the page says "Building automatically. You can close this page." with **Stop**; afterwards it explains why it stopped.

## Consequences
- **Builds start with the page closed,** with the person's own authority and audit trail (events name the person).
- **The API process now does background work.** The work is only database steps through existing services: no models, no broker calls, nothing slow.
- **A person who leaves the workspace** drops out of `autopilot_work`, so their autopilot no longer acts.
