# Installation Guide

AgentFlow is self-hosted. These steps install it on one machine (tested on Windows 11 with PowerShell; the backend and frontend also run on Linux, as in CI).

## 1. Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Git | any recent | |
| uv | 0.12+ | then `uv python install 3.12` |
| Node.js / npm | 24 / 11 | |
| Docker Desktop (or Docker Engine) | 29+ | PostgreSQL, Redis, sandbox images, previews |
| A model API key | optional | Without one, AgentFlow runs with its deterministic mock model |

## 2. Get the code

```powershell
git clone https://github.com/CodeWithShivram/AgentFlow.git
cd AgentFlow
```

## 3. Configure

```powershell
Copy-Item .env.example .env
```

Edit `.env`:
- **Passwords and keys:** replace every `change-me` (database, Redis, API and worker role passwords, JWT signing key of 32+ characters).
- **Real models:** `MODEL_PROVIDER=litellm`, `MODEL_NAME` (for example `gemini/gemini-3.5-flash-lite`) and `MODEL_API_KEY`.
- **Workspace model keys:** a master key from `cd backend; uv run python -m app.llm.keys new-master-key`, stored as `MODEL_KEYS_MASTER_KEY`.
- **Storage:** `ARTIFACT_STORAGE_ROOT` and `PROJECT_WORKSPACE_ROOT` must be absolute paths outside the repository.

Never commit `.env`; it is gitignored.

## 4. Install dependencies

```powershell
cd backend;  uv sync;  cd ..
cd frontend; npm ci;   cd ..
```

## 5. Build the sandbox images (once, about 5–15 minutes)

```powershell
powershell -ExecutionPolicy Bypass -File scripts/sandbox.ps1 build
```

This builds `agentflow-sandbox/python-3.12:1`, `node-24-typescript:1`, `python-3.12-web:1` and `node-24-react:1`. They are never pulled at run time.

## 6. Start everything

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 up
```

`up` starts PostgreSQL and Redis, applies migrations, provisions database roles, seeds the built-in agents and prices, then starts the API (port 8010), worker, Beat and web app (port 3000).

Open **http://localhost:3000** and create an account.

## 7. Check the installation

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 status   # all processes running, API ready, sandbox images present
```

## Uninstall

`scripts/dev.ps1 down` stops everything and keeps the data. Removing the data volumes (`scripts/infra.ps1 destroy-data`) deletes all AgentFlow data permanently.
