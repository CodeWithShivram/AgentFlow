# ADR-0070: Editing the planned user flows

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.25
- Amends: ADR-0062 (flows are written by the planner)

## Context
- **The flows define "verified" for a web project, but only the planner wrote them.** A wrong expectation, like the recipe-box flow wanting a "Snack" category the request never asked for, sent rework after a non-problem. People could not correct it or add the journey they care about.

## Decision
- **Endpoint:** `PATCH …/workflows/{id}/ui-flows {flows, revision}` (MEMBER) replaces `project_spec.ui_flows`. It is validated by the plan schema's `UiFlow` (`app/schemas/flows.py`; at most 3 flows of 10 steps; `fill` needs a value, others have none), under the workflow lock and revision. It bumps `revision` and records `PROJECT_FLOWS_UPDATED` (planning category; migration 0041) with the user and the number of flows.
- **When it is allowed:** only for web projects (a profile with a browser check), and only before the build runs (PLANNING, AWAITING_APPROVAL, READY) or while it is stopped (PAUSED, BLOCKED). Otherwise 409 `FLOWS_NOT_EDITABLE`. Tasks already running keep the flows they were given; resuming a blocked project re-runs the gate with the edited flows.
- **UI:** the project page's "Planned user flows" card has **Edit flows** for members: name each flow; each step is an action (Click, Fill, See text), a target and a value for Fill; add or remove steps and flows; save with the workflow's revision. Empty steps and flows are dropped before saving.

## Consequences
- **People own the definition of done** for their web projects, and a wrong expectation is fixed in the flow instead of in the code.
- **Edited flows are plan data,** shown and stored like the planner's: plain text, never instructions to the platform.
