# Scope and Limitations

## In scope

- Single-host, self-hosted operation for one team.
- Multi-step AI work with verification and human oversight.
- Software projects on four curated stacks.
- Bring-your-own model keys.

## Out of scope (by design, today)

- Hosted multi-tenant SaaS operation (see the open items below).
- Arbitrary stacks or dependencies: each stack profile fixes its packages, which are pre-installed in an offline sandbox image.
- Deploying generated projects to the cloud: AgentFlow delivers ZIPs and local previews.

## Known limitations

| Area | Limitation |
|---|---|
| Hosting | OD-14 (trusted proxy IPs), OD-19 (same-host frontend/API, CSP nonces) and OD-20 (non-superuser schema owner) must be resolved before hosting. A security review, load tests and backups (Steps 8.5–8.6) are not done. |
| Sandbox | Docker hardening only. Stronger isolation (gVisor or rootless) is recommended before running untrusted users' prompts (ADR-0050). |
| Live preview | Reachable only on the AgentFlow host (`127.0.0.1`); expires after 15 minutes; at most 3 per workspace. |
| Costs | Calls to models without a configured price are recorded as unpriced (NULL), not estimated. |
| Windows | Developer scripts are PowerShell. Celery uses the solo pool on Windows (one job at a time per worker). |
| Testing | No measured code coverage and no load or performance tests. The 18 Playwright end-to-end journeys run locally, not in CI. |
| Models | Output quality depends on the configured model. Fix rounds are bounded (2 per resume). |
| License | No license file: the code is "all rights reserved" until one is chosen. |
