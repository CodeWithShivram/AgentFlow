# Features

Status key: **Implemented** (in code, covered by tests) · **Partial** (works, with stated limits) · **Planned** (not started).

## Platform

| Feature | Status | Notes |
|---|---|---|
| Accounts, sign-in, sessions | Implemented | Argon2id; cookie-only JWT; refresh rotation and revocation; CSRF; rate limits |
| Workspaces, roles, invitations | Implemented | OWNER / ADMIN / MEMBER / VIEWER; non-members get 404 |
| Row-level security | Implemented | Every workspace table; restricted API and worker roles |
| Agent registry | Implemented | Versioned immutable configurations, tool catalog, 7 built-in agents, admin-approved proposals |
| Request analysis and clarifying questions | Implemented | |
| Plan drafts, validation, confirmation | Implemented | JSON-schema and DAG checks; errors block, warnings need acknowledgement |
| Approval policies, pauses, deadlines, budgets | Implemented | |
| Parallel scheduling and agent execution | Implemented | Dependency-aware, per-workflow limits, guarded attempts |
| Tool gateway with audit | Partial | Gateway, catalog and audit are implemented (strict schemas, at most 50 calls per attempt, argument hashes only); no catalog tool has an implementation yet, so agents work without tools. Software files are applied by the platform, not by agent tools |
| Deterministic + semantic verification | Implemented | Versioned rules; independent model evaluation |
| Automatic rework, reassignment, escalation | Implemented | Bounded policy `retry/v1` |
| Human interventions and approval audit | Implemented | Expiry, rejection notes, role-checked decisions |
| Recovery sweep | Implemented | Lost attempts, lost dispatches, interrupted planning |
| Usage, pricing, costs, budgets | Partial | Machinery complete; real provider prices must be supplied (never invented) |
| Analytics, metrics, timeline, report | Implemented | |
| Task graph view | Implemented | Accessible SVG with the critical path |
| Safe workflow replay | Planned | Step 8.4 |

## Software projects

| Feature | Status | Notes |
|---|---|---|
| Curated stacks | Implemented | Python CLI/API, FastAPI + HTML web app, Node/TypeScript, React (Vite) |
| Starter files, per-task file scopes | Implemented | |
| Per-project Git workspaces | Implemented | Hardened git: no hooks, no global config |
| Sandbox integration gate | Implemented | Typecheck/compile, tests, build, static web checks, headless-browser flows and screenshots |
| Automatic fix rounds; joint fixes for code and its tests | Implemented | Bounded; then the project blocks for a person |
| Verified / partial packaging | Implemented | Secret scan, manifest, build report, run guide |
| Change requests and version diffs | Implemented | |
| Re-running checks on completed projects | Implemented | Never changes the status |
| Live preview | Partial | Isolated; reachable only from the AgentFlow host |
| Build it for me | Implemented | Server-side autopilot acting as the person |
| Attention reasons and stall detection | Implemented | |
| Build-quality panel | Implemented | First-time pass rate and fix rounds per stack |

## Models

| Feature | Status | Notes |
|---|---|---|
| Provider abstraction (LiteLLM) + mock provider | Implemented | Tests run offline |
| Transient retry and fallback model | Implemented | |
| Workspace model keys (encrypted) | Implemented | AES-256-GCM, never returned |
| Ordered failover with rests | Implemented | Rate limit, out of credit, rejected, model unavailable |
| Model per job | Implemented | Planning, building, fixing, reviewing |
| Master-key rotation, per-key spending limits | Planned | |
