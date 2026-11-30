# Deployment Guide

## 1. Supported deployment today: single host (local or a private server)

This is what the repository supports and tests. Follow `../11_User_Documentation/INSTALLATION_GUIDE.md`, then:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 up
```

| Component | How it runs | Port |
|---|---|---|
| PostgreSQL 18.6, Redis 8.10.3 | Docker Compose (`infrastructure/docker/docker-compose.yml`), named volumes, health checks | 127.0.0.1:5432 / 6379 |
| API | `uvicorn app.main:create_app --factory --port 8010 --loop asyncio:SelectorEventLoop` | 8010 |
| Worker | `celery -A app.worker.celery_app worker --pool=solo -Q execution,maintenance` | — |
| Beat | `celery -A app.worker.celery_app beat` | — |
| Web | Next.js (`npm run dev` via the script; `npm run build && npm start` for a production build) | 3000 |
| Sandbox / previews | Docker containers started by the worker | previews on 127.0.0.1:random |

`dev.ps1 up` also applies migrations, provisions database roles, seeds agents and loads prices. It refuses to start while another AgentFlow process of the repository runs.

## 2. Environment configuration

All configuration is in `.env` (template: `.env.example`).

**Required in production:**
- `APP_ENV=production`;
- unique strong passwords;
- JWT keys of 32+ characters;
- `AUTH_COOKIE_SECURE=true`;
- HTTPS origins in `CORS_ALLOWED_ORIGINS`;
- a stable `MODEL_KEYS_MASTER_KEY`.

With `APP_ENV=production`, the application refuses to start with placeholder secrets or insecure settings.

## 3. Production deployment options (not implemented; design is Step 8.7)

There is no production deployment configuration in the repository: no Dockerfiles for the API or web, no Kubernetes, no Terraform. The following is guidance consistent with the current architecture, **not a tested setup**:

| Option | Fit | Notes |
|---|---|---|
| One Linux VM (2–4 vCPU, 8 GB+) with Docker | Best match | Run PostgreSQL/Redis in Compose, the API and Next.js behind a reverse proxy (Caddy or nginx) with TLS on **one host name** (required by OD-19 for CSRF cookies). Workers need the Docker socket for the sandbox, so keep them on this trusted host. Low cost (a small cloud VM). |
| Managed PostgreSQL + Redis, VM for the app and workers | Later | Keep the RLS roles; the worker still needs Docker locally |
| Serverless / PaaS | Poor fit | Workers need Docker to run sandboxed checks |

**Before any internet-facing deployment:**
- resolve OD-14 (trusted proxy IPs for rate limiting), OD-19 (same host, CSP with nonces) and OD-20 (non-superuser schema owner);
- run the security review (Step 8.5);
- set up backups (`BACKUP_AND_RECOVERY.md`).

## 4. Build and release process
- **Releases** are recorded in `CHANGELOG.md` (Semantic Versioning: 0.1.0, 0.2.0, Unreleased). There is no automated release pipeline or tagging workflow.
- **Each change** is one commit per implementation step, gated locally (`scripts/check.ps1`) and in CI.
- **Frontend production artifact:** `npm run build` (the `.next` output). **Backend:** the locked uv environment. **Sandbox images:** `scripts/sandbox.ps1 build`.

## 5. Scaling considerations
- **API:** stateless apart from cookies; run several instances behind the proxy. The autopilot loop tolerates several instances.
- **Workers:** Celery prefork on Linux for concurrency; the solo pool on Windows. Each sandbox check uses at most 1 CPU, 1 GB RAM and 256 PIDs, which sizes the host.
- **PostgreSQL** is the bottleneck for state; no load tests exist to size it (Step 8.5).
