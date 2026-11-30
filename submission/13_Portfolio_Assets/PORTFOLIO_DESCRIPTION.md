# Portfolio Description — AgentFlow

## Short GitHub description (≤ 350 characters)
Self-hosted multi-agent AI platform: turns one prompt into a planned, agent-built, sandbox-tested and verified software project you can download. FastAPI · Celery · PostgreSQL (RLS) · LangGraph · LiteLLM · Next.js.

## Detailed GitHub description
AgentFlow orchestrates specialised AI agents to deliver work you can trust.
- **Planning:** a natural-language request is analysed, planned as a validated task graph, and executed by agents in parallel.
- **Verification:** every result is checked by platform-owned rules and an independent AI review before it counts.
- **Software projects:** AgentFlow writes the code into a per-project Git repository, runs the stack's real checks (type checks, tests, build, a headless-browser test of planned user flows) in an isolated Docker sandbox, fixes failures automatically within bounds, and packages a verified, secret-scanned ZIP. Web apps can be previewed live in isolation.
- **Control:** approvals, budgets, an audit trail, per-call cost accounting, row-level security for tenants, and encrypted per-workspace model keys with automatic failover.

## Resume-ready summary
Designed and built **AgentFlow**, a self-hosted multi-agent AI orchestration platform:
- turns natural-language requests into verified work and generates tested software projects end to end;
- built with FastAPI, Celery, PostgreSQL row-level security, LangGraph, LiteLLM and Next.js;
- about 74k lines of code and tests, 97 API operations, 37 tables, 83 architecture decision records, and 1,742 automated tests, including real-Docker sandbox tests and 18 browser end-to-end journeys.

## Technical highlights
1. **Platform-owned verification:**
   - versioned deterministic checks plus an independent semantic evaluation;
   - a PostgreSQL trigger guarantees that only verified tasks can be completed.
2. **Reliable background work:**
   - a transactional outbox with idempotent consumers and a recovery sweep for lost attempts and dispatches;
   - claim → work outside transactions → finish, for long jobs.
3. **Tenant isolation in the database:** PostgreSQL row-level security with restricted API and worker roles, on top of application role checks (non-members get 404).
4. **Safe execution of generated code:**
   - offline, read-only, non-root, capability-free Docker containers with limits;
   - live previews on an internal network behind a localhost-only relay, tested to block internet and host access.
5. **Self-correcting builds:**
   - failing checks are attributed to the owners of the failing files;
   - joint fixes for code and its tests;
   - planned user flows act as the shared specification;
   - a build-quality panel measures first-time pass rates.
6. **Model access engineering:**
   - one gateway for every call, with usage and cost per attempt;
   - workspace keys encrypted with AES-256-GCM (bound associated data);
   - ordered failover with rests for rate limits and exhausted credit;
   - a model per job.
7. **Honest numbers:** costs never invented (unpriced stays NULL), cost bases never mixed, rates never shown as 0% when unmeasured, estimates labelled as ranges with confidence.

## Key engineering challenges
- Keeping AI agents from "grading their own homework" (platform verification, database-enforced completion).
- Making background work exactly-once *in effect* without claiming exactly-once delivery (outbox + inbox + idempotent jobs).
- Running untrusted generated code and previews safely on a developer machine.
- Converging automatic fixes when different agents own the code and its tests (fix attribution, joint fixes, flows as specification).
- Parallel test runs against shared PostgreSQL and Redis without cross-talk (per-process databases, roles and Redis databases; deadlock-safe role provisioning).

## Architectural decisions worth discussing
Modular monolith over microservices (ADR handoff §3) · central state machine with an actor per edge (ADR-0009) · transactional outbox (ADR-0010) · RLS as a second security layer (ADR-0012) · LangGraph limited to decisions (ADR-0025) · Docker sandbox fail-closed (ADR-0050) · integration gate (ADR-0051) · server-side autopilot acting *as* the person (ADR-0077) · encrypted workspace keys with failover (ADR-0082).

## Interview discussion points
- How do you stop an LLM agent from claiming success? (Contracts, typed submissions, deterministic + semantic checks, database trigger.)
- What happens if a worker crashes mid-task? (Leases, attempt guards, recovery sweep, idempotent consumers.)
- How is tenant data isolated if an application bug skips a role check? (RLS policies with a restricted role.)
- How do you test code that calls paid models? (Mock adapter, LiteLLM offline mocks, never a real key in tests.)
- How would you deploy this for real users? (Single host behind TLS on one host name, OD-14/19/20, backups, load tests: an honest list of what is not done yet.)

## LinkedIn project description
**AgentFlow — multi-agent AI platform that ships tested software from a single prompt.**
I built a self-hosted platform where specialised AI agents plan, build and fix software, but the platform, not the AI, decides when the work is done. Every project is tested in an isolated sandbox (type checks, unit tests, build, browser tests of user flows) before it is packaged as a verified ZIP. It also covers approvals, budgets and cost tracking, tenant isolation with PostgreSQL row-level security, and encrypted per-workspace model keys with automatic failover. Stack: Python/FastAPI, Celery, PostgreSQL, Redis, LangGraph, LiteLLM, Next.js/React, Docker.
