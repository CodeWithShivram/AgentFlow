# Known Issues

| ID | Issue | Impact | Workaround / plan |
|---|---|---|---|
| KI-1 | Symlink tests are skipped on Windows without the symlink privilege | 2 tests don't run locally | They run in Linux CI |
| KI-2 | Backend suite runtime varies (8.5–18 min) with machine load | Slow feedback | `scripts/quick.ps1 -Tests` for fast checks; full gate before commits |
| KI-3 | Docker Desktop occasionally stops under heavy load (observed once on 2026-11-29) | Integration tests error out | Restart Docker; re-run |
| KI-4 | Live previews only reachable from the AgentFlow host | Cannot share a preview link | Download the ZIP, or add a reverse proxy (out of scope) |
| KI-5 | Model costs show as unpriced for models without a loaded price | Cost reports incomplete | Load provider prices (`app/llm/pricing.json`) |
| KI-6 | Changing `MODEL_KEYS_MASTER_KEY` makes stored workspace keys unreadable | Keys rest as KEY_INVALID | Keep the master key stable; re-enter keys; rotation planned |
| KI-7 | Celery solo pool on Windows runs one job at a time | Builds queue behind each other | Use Linux workers (prefork) for concurrency |
| KI-8 | Projects whose plan asked for a task no agent can do stay READY without an agent | Project needs a person | Shown as "Task has no agent"; assign in Plan & controls or cancel |
| KI-9 | Fix rounds can alternate between the owners of different files | More check runs | Joint fixes for code and tests (ADR-0081) and flows as the shared spec (ADR-0080) reduce this; measured by the build-quality panel |
| KI-10 | README described v0.1.0 before this submission | Misleading first impression | Updated in this submission |
