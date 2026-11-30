# Backup and Recovery

**Status: not implemented.** Backup/restore and operational runbooks are Step 8.6 of the implementation plan (not started). This document records what must be protected and a recommended procedure. It has **not** been tested.

## What holds state

| Data | Location | Loss impact |
|---|---|---|
| PostgreSQL database | Docker volume (`infrastructure/docker`) | Everything: users, workspaces, workflows, history, usage, keys (encrypted) |
| Artifacts (ZIPs, reports, screenshots) | `ARTIFACT_STORAGE_ROOT` | Downloads become unavailable |
| Project workspaces (Git repositories) | `PROJECT_WORKSPACE_ROOT` | Change requests and re-checks impossible |
| `.env` (including `MODEL_KEYS_MASTER_KEY`) | Repository root (gitignored) | Without the master key, stored model keys are unreadable |

Redis holds no authoritative state (broker messages are recreated from the outbox).

## Recommended procedure (untested)
1. **Database:** `pg_dump` (custom format) of the `agentflow` database daily, run as the admin user inside the container; keep 7 daily and 4 weekly copies, encrypted.
2. **Files:** copy both storage roots after the dump (artifacts are immutable; workspaces are Git repositories).
3. **Secrets:** store `.env` separately in a password manager or vault, never with the data backups.
4. **Restore:** stop the stack (`dev.ps1 down`) → restore the database → restore the storage roots → `alembic upgrade head` → `python -m app.db.roles provision` → `dev.ps1 up` → check `/health/ready`.
5. **Test the restore** on a separate machine at least once before relying on it.

## Recovery from process failures (implemented)
- **Lost workers:** the recovery sweep (every 60 s) closes lost attempts, resends unclaimed dispatches and fails interrupted planning.
- **Outbox rows** are retried with backoff.
- **Previews and sandbox leftovers** are removed by expiry and the hourly sweep.
