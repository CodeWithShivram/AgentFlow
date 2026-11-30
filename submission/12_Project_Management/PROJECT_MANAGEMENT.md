# Project Management

## Method
AgentFlow was built in **numbered implementation steps** (`IMPLEMENTATION_PLAN.md`), grouped into phases:
- **One step, one commit:** each step ends with exactly one Conventional Commit after all quality gates pass.
- **Records:** each step updates `progress.md` (what was done, checks run, limitations) and usually adds an ADR in `docs/ADR/`.
- **Specification:** the original specification is `AGENTFLOW_HANDOFF.txt`. Accepted ADRs supersede it where they differ.

## Phases and status

| Phase | Scope | Status |
|---|---|---|
| 1 — Foundation | Monorepo, auth, workspaces + RLS, agent registry, workflows, background execution, frontend | Done (released as `v0.1.0`, 2026-11-12) |
| 2 — Intelligent planning | Model gateway, prompt analysis, plan drafts, DAG validation, confirmation | Done |
| 3 — Specialised agents | Agent runtime, tools gateway, specialists, selection | Done |
| 4 — Orchestration and scheduling | LangGraph orchestration, checkpoints, scheduling, outbox hardening | Done |
| 5 — Verification and recovery | Deterministic + semantic verification, rework, replanning, escalation | Done |
| 6 — Human intervention | Interventions, pauses, expiry, approval audit | Done |
| 7 — Observability and cost | Pricing, costs, budgets, analytics, metrics, timeline, report | Done |
| 8 — Product completion | 8.1 DAG view, 8.2 analytics UI done; 8.3 moved to 9.1; **8.4–8.7 not started** | Partial |
| 9 — Software project generation | 39 steps (9.1–9.39), released as `v0.2.0` (2026-11-26) and continued | Done |

## Timeline (from Git history)

| Date | Commits | Milestone |
|---|---|---|
| 2026-11-07 → 11-09 | 10 | Repository, tooling, first foundation steps |
| 2026-11-12 | 6 | `v0.1.0` released (Phase 1) |
| 2026-11-13 → 11-19 | 33 | Phases 2–8.2 |
| 2026-11-26 | 12 | Phase 9 planned and `v0.2.0` released |
| 2026-11-27 → 11-29 | 36 | Phase 9 extensions: web UI, change projects, previews, React stack, model keys, quality panel |
| **Total** | **97 commits** | |

## Open decisions (from `progress.md`)
- **OD-14:** trusted proxy IP handling, before hosted deployment.
- **OD-19:** the hosted frontend must share a host with the API (CSRF cookie readability); CSP with nonces.
- **OD-20:** a non-superuser schema owner for migrations, before any hosted deployment.

## Remaining backlog
See `../01_Project_Overview/FUTURE_ENHANCEMENTS.md`.

## Risks

| Risk | Mitigation |
|---|---|
| Model behaviour varies between runs | Platform-owned verification, bounded fix rounds, build-quality measurement |
| Single maintainer | ADRs and `CLAUDE.md` rules make decisions and conventions explicit |
| Hosting security gaps | Steps 8.5–8.7 before any hosted use |
