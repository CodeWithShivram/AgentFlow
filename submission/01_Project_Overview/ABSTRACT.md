# Abstract

Large language models can write code and documents, but turning a single request into trustworthy, finished work takes more than one model call. The work needs planning, division into tasks, execution, independent verification, recovery from failure, human oversight and cost control.

**AgentFlow** is a self-hosted multi-agent orchestration platform that provides this structure:
- A natural-language request is analysed, planned as a validated task graph (DAG) and assigned to specialised agents.
- The tasks are executed in the background under concurrency, budget and deadline limits.
- Each result is accepted only after deterministic, versioned platform checks and an independent semantic evaluation.

For software projects, AgentFlow:
- writes the generated code into a per-project Git workspace;
- runs the stack's real quality checks (type checks, unit tests, builds and a headless-browser test of planned user flows) inside a hardened Docker sandbox;
- schedules bounded automatic fixes for failures;
- packages a secret-scanned, verified ZIP with a build report.

The system is a FastAPI and Celery modular monolith with a Next.js frontend. It uses:
- PostgreSQL as the single source of truth, with row-level security for tenant isolation;
- a transactional outbox for reliable background dispatch;
- an append-only event history;
- per-call usage and cost accounting.

The repository contains about 28,000 lines of backend code, 23,000 lines of backend tests and 23,000 lines of frontend code, documented by 83 architecture decision records. In the run recorded for this submission (2026-11-29), 1,496 backend tests, 226 frontend tests and 18 browser end-to-end journeys passed.
