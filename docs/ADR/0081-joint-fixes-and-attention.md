# ADR-0081: Joint fixes for code and tests, and why a project needs a person

- Status: Accepted
- Date: 2026-11-29
- Implements: Step 9.37
- Extends: ADR-0056 (integration fix rounds), ADR-0053 (project progress)

## Context
- **Fixes bounced between two agents.** In the live tip calculator, one failure named files of the UI task (`src/App.tsx`) and of the tests task (`tests/App.test.tsx`). Each owner got its own fix task. The two agents could not see each other's changes, so fix rounds alternated between them (10 runs in total).
- **Idle projects looked busy.** Six projects had been "Planning" or "Running" for days. Four were waiting for a person (failed planning, a plan to confirm). Two had a ready task with no eligible agent. The project list showed only the status, and the page said "cannot continue on its own" without saying why.
- **Merging the checks into one container was considered and dropped.** Measured React check runs take about 11 s in total (typecheck 1 s, tests 2.5 s, build 1.2 s, browser 6 s, container start included). Build time goes to model calls, not checks.

## Decision
- **Joint fix tasks** (`integration_rework.fix_groups`, pure):
  - **When:** the failing output names files of both the tests' owner (a task whose scope lies in the profile's `test_paths`) and a code owner.
  - **What:** one fix task owns both scopes. It is led by the code owner with `ui_development` if there is one, else one owning no shared (setup) files, else the first. It keeps the lead's skills and agent version.
  - **Details:** the title ends "and its tests"; criteria are joined, with colliding ids prefixed; effort is the largest of the group.
  - **Otherwise unchanged:** unattributed failures still ask every owner separately. The next round's newest owner of both scopes is the joint fix task.
- **Attention reasons** (`app/services/attention.py`): `reasons(workflow, activity, now)` is pure and returns fixed codes:
  - OPEN_REQUESTS, PLANNING_FAILED, QUESTIONS, PLAN_READY, APPROVAL_NEEDED, READY_TO_START, NO_AGENT, TASKS_NEED_PEOPLE, PAUSED, BLOCKED, STALLED.
  - Steps "Build it for me" takes itself are left out while it is on.
  - **STALLED:** the project is running, or planning with a job pending; nothing is in flight (no queued or running task, no unpublished outbox row, no running check); and there has been no workflow event for 15 minutes.
  - `activities` counts the inputs in a few grouped queries per workspace.
- **API:**
  - `GET …/workflows/attention` (VIEWER) returns `{project id: codes}` for active software projects that have any.
  - Project progress gains `attention`, and STALLED makes the phase NEEDS_ATTENTION.
- **UI:**
  - The project list shows a short amber badge per reason, with the full sentence as its title. It refreshes every minute.
  - The project page's Needs attention callout lists each reason's sentence and links only where to act (Requests or Plan & controls).

## Consequences
- **One agent fixes a page and its tests together,** seeing both scopes' current files.
- **People can see which projects need them and why,** from the list. Truly stalled projects stand out instead of looking busy.
- **The threshold is a fixed rule:** 15 minutes, well above the recovery sweep's resend times.
