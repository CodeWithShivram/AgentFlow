# ADR-0075: Sweeping sandbox leftovers

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.31
- Amends: ADR-0050 (sandbox)

## Context
- **Interrupted runs can leave things behind.** A worker crash, a stopped stack, or a slow Docker during cleanup can leave `agentflow-sbx-…` containers and temporary copies (`agentflow-sbx-*`, `agentflow-pkg-*` in the temp folder). Earlier work made their removal best-effort, so a run's result never depends on it, but nothing collected what was left.

## Decision
- **`sandbox.runner.sweep_leftovers`,** called by the existing hourly cleanup job, removes:
  - containers whose name starts with `agentflow-sbx-` and that were created more than 2 hours ago (`docker rm --force`);
  - folders in the system temp directory that start with `agentflow-sbx-` or `agentflow-pkg-` and are older than 2 hours (made writable first, then deleted).
- **Nothing else is touched:** other names, and symlinks, are left alone. Two hours is far beyond any sandbox run (the sandbox timeout is minutes).
- **If Docker is unavailable,** only the folders are swept. The counts (`sandbox_containers`, `sandbox_folders`) join the cleanup job's result.

## Consequences
- **Leftovers stop piling up** on long-running machines.
- **Leftover files in project workspaces and artifact storage** (ADR-0047) are a separate sweep, not covered here.
