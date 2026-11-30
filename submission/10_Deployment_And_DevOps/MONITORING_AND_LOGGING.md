# Monitoring and Logging

## Logging (implemented)
- **Format:** JSON logs through Python `logging` (never `print`), with a redaction filter for configured secrets (database passwords, JWT keys, model keys, master key).
- **Correlation:** every request gets a `request_id`, returned as `X-Request-ID` and included in error bodies.
- **Workers** log outcomes per job (`event_id`, outcome codes). Prompts, model outputs and agent text are never logged.
- **LiteLLM's loggers** are routed through the same handler at WARNING.
- **Local log files:** `scripts/dev.ps1 logs` shows the API, worker, Beat and web logs.

## Health and readiness (implemented)
- `GET /api/v1/health/live`: process up.
- `GET /api/v1/health/ready`: database, Redis and a fresh outbox-relay heartbeat.

## Product-level observability (implemented)
- **Usage:** a usage row per model call (provider, model, key, tokens, latency, cost and cost basis) and tool-invocation rows.
- **Analytics and history:** the analytics API and UI (costs, tokens, agents, latency and failure metrics); the workflow timeline (append-only events); execution reports.
- **Projects:** attention reasons (including stalled projects) and the build-quality panel.

## Not implemented
Metrics export (Prometheus/OpenTelemetry), dashboards, alerting, log shipping and retention policies. Recommended before hosting: forward JSON logs to a central store, and alert on readiness failures, outbox backlog and stalled projects.
