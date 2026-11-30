# AgentFlow — Project Overview

**AgentFlow turns one plain-language request into planned, verified work by a team of AI agents. For software projects, it delivers a tested, downloadable codebase.**

## What it is

AgentFlow is a self-hosted web platform that orchestrates several specialised AI agents. You describe what you want, and AgentFlow:

1. **Understands the request.** It analyses the prompt and asks clarifying questions when something is ambiguous.
2. **Plans the work** as a graph of tasks with dependencies, effort estimates and, for software, the files each task owns.
3. **Gets people's approval** when the workspace's policy requires it.
4. **Runs the tasks** with the best-suited agent (Developer, Frontend Developer, QA, Researcher and others), in parallel where dependencies allow.
5. **Verifies every result itself.** Fixed platform checks come first, then an independent AI review. An agent can never mark its own work as done.
6. **For software:**
   - it builds the project in its own Git repository;
   - runs its type checks, tests, build and a headless-browser check in an isolated Docker sandbox;
   - fixes failures automatically, a bounded number of times;
   - packages a **verified ZIP**, and can run a **live preview** of web apps.
7. **Reports everything:** progress, a timeline, a final report, and the usage and cost of every model call.

## Who it is for

| User | What they get |
|---|---|
| Developers and small teams | Working, tested prototypes (CLIs, APIs, web apps, React sites) from a prompt, with full history |
| Engineering leads | Control: approval policies, budgets, deadlines, roles, audit trails, cost reports |
| Operators | A self-hosted system: their data, their model keys, no SaaS dependency beyond the model APIs |

## How it is different

- **Verification is owned by the platform,** not the agent. Software counts as "done" only when it passes the stack's real checks in a sandbox. A database trigger enforces that only verified tasks complete.
- **Everything is recorded:** append-only events, immutable plan versions, per-call usage with its cost basis (actual, estimated or mock, never mixed), and approval decisions.
- **Generated code is untrusted:** it runs only in throwaway containers with no network, a read-only root, no Linux capabilities and resource limits.
- **Multi-tenant from day one:** PostgreSQL row-level security scopes every query to the user's workspaces.
- **Bring your own model keys:** keys are encrypted and tried in order, with automatic failover when one is rate limited or out of credit, and a model can be chosen per job.

## What is implemented (verified)

See `FEATURES.md` for the full, status-labelled list and `../00_Project_Discovery/PROJECT_DISCOVERY.md` for the evidence. In short: Phases 1–7 and 9 of the implementation plan are complete (85 steps). Steps 8.4–8.7 (replay, security review and load tests, backups, production deployment design) are not started.

## Technology at a glance

FastAPI + SQLAlchemy + PostgreSQL 18 (RLS) · Celery + Redis · LangGraph · LiteLLM · Next.js 16 + React 19 + TypeScript · Docker sandbox images · GitHub Actions.
