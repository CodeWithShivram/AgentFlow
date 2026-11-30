# Contributing to AgentFlow

Thanks for your interest. AgentFlow follows strict engineering rules; please read them before opening a pull request.

## Before you start

1. Read `CLAUDE.md` (engineering rules), `progress.md` (current state) and the step you are working on in `IMPLEMENTATION_PLAN.md`.
2. Read the ADRs that touch your area (`docs/ADR/`). If your change alters a decision, add a new ADR instead of editing an accepted one.
3. Set up the project with `submission/07_Implementation_Guide/DEVELOPER_GUIDE.md`.

## Making a change

- **Scope:** keep changes to one step or one fix. No speculative abstractions; no new dependency without stating why.
- **Rules:**
  - status changes go through the workflow engine;
  - background work goes through the outbox;
  - model calls go through the gateway;
  - generated code runs only in the sandbox.
- **Schema changes:** a reviewed Alembic migration, with RLS policies and worker grants where needed, plus upgrade/downgrade test coverage.
- **Tests:** add or update tests with every behaviour change. Never weaken or delete a test to make it pass.

## Before opening a pull request

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
```

All gates must pass: ruff, mypy, alembic check, pytest, eslint, tsc, vitest, next build.

- **Commits:** use Conventional Commits (`feat(projects): …`, `fix(models): …`).
- **Docs:** update `progress.md`, `IMPLEMENTATION_PLAN.md` and the relevant ADR.
- **Secrets:** never commit `.env`, keys, tokens, logs or local data. `.env.example` holds placeholders only.

## Reporting bugs and security issues

See `SUPPORT.md`. Please report security issues privately, not in public issues.

## Code of conduct

Participation is governed by `CODE_OF_CONDUCT.md`.
