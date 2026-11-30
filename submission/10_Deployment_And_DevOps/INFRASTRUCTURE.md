# Infrastructure

![Deployment](../03_System_Architecture/diagrams/png/11_deployment.png)

## Components

| Component | Definition in repo | Notes |
|---|---|---|
| PostgreSQL 18.6-alpine | `infrastructure/docker/docker-compose.yml` | 127.0.0.1 only, password from `.env`, named volume, health check |
| Redis 8.10.3-alpine | same | 127.0.0.1 only, password, named volume |
| Sandbox images | `infrastructure/sandbox/{python-3.12,node-24-typescript,python-3.12-web,node-24-react}/Dockerfile` | Built locally (`scripts/sandbox.ps1 build`), base images pinned by digest, packages from lockfiles, never pulled at run time |
| Artifact storage | `ARTIFACT_STORAGE_ROOT` (local disk, outside the repo) | Keys `<workspace>/<artifact>`; SHA-256 verified on download |
| Project workspaces | `PROJECT_WORKSPACE_ROOT` (local disk, outside the repo) | One hardened Git repository per project |
| Preview networks | Created per preview (`agentflow-prv-*`, `--internal`) | Removed on stop, expiry or by the hourly sweep |

## Host requirements (observed on the development machine; not a sizing study)
- **Docker:** Docker Desktop or Engine with about 4–5 GB of sandbox images (the web image is about 2.2 GB on disk).
- **Memory:** 16 GB RAM was enough for the full stack plus parallel tests. Low free memory coincided with slow test runs.
- **Sandbox runs** are limited to 1 CPU, 1 GB RAM, 256 PIDs and a 256 MB tmpfs each.

## Network
Only the web app (3000) and API (8010) need to be reachable by users. PostgreSQL, Redis and previews bind to 127.0.0.1. Outbound HTTPS to model providers is needed only by the workers.
