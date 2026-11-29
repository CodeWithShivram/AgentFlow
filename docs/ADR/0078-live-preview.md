# ADR-0078: Live preview of generated web apps

- Status: Accepted
- Date: 2026-11-29
- Implements: Step 9.34
- Extends: ADR-0050 (sandbox), ADR-0057 (web UI projects)

## Context
- **People want to click around the app before downloading it.** Today they see a screenshot and flow screenshots (ADR-0057, ADR-0074). To try the app itself they have to download, unpack and run it.
- **Generated code is untrusted.** The sandbox (ADR-0050) runs it with no network at all. A preview needs exactly one inbound path, and nothing else.

## Decision
- **Two containers per preview** (`app/sandbox/preview.py`; names derived from the preview id, prefix `agentflow-prv-`):
  - **The app container** runs `python -m uvicorn <package>.main:app` from a copy of the project, on its own `docker network create --internal` network. That network has no route to the internet or the host. The container has the sandbox's hardening: read-only root, tmpfs `/tmp`, `--cap-drop ALL`, `no-new-privileges`, non-root user, pids, memory and CPU limits, `--pull never`, and the built `python-3.12-web:1` image.
  - **The gateway container** runs only platform code: `FORWARDER`, a TCP relay to `app:8000`. It starts on the default bridge, publishing one port on **127.0.0.1 only** (`--publish 127.0.0.1::8080`), and is then connected to the internal network. It is hardened the same way, with smaller limits. The project's code never runs in it.
- **Lifecycle** (`project_previews`, migration 0043, row-level security; statuses STARTING, RUNNING, STOPPED, FAILED):
  - `POST …/workflows/{id}/preview` (MEMBER) is for web projects (`python-3.12-web`) in COMPLETED, BLOCKED or PAUSED. The workflow lock ensures one active preview per project. A workspace can have at most 3 active previews (`PREVIEW_LIMIT_REACHED`). The request writes a `project.preview_start` outbox row; the API never calls Docker.
  - **The worker** (`app/projects/preview_job.py`) follows claim → start the containers outside any transaction → finish. The result is RUNNING with the port, or FAILED with a fixed code (NO_WEB_APP, APP_DID_NOT_START, WORKSPACE_MISSING, DOCKER_UNAVAILABLE, IMAGE_MISSING, PREVIEW_START_FAILED). A failed start removes what it created. If the preview was stopped while starting, the start job removes the containers itself.
  - `DELETE …/preview` marks the preview STOPPED and writes `project.preview_stop`. The worker removes the containers, network and copy; this is idempotent because names come from the id.
  - **Expiry:** every preview stops after **15 minutes**. A Beat task (`agentflow.stop_expired_previews`, every 60 s) handles this. Crash leftovers (`agentflow-prv-*` containers, networks and temp folders) are removed by the hourly sweep (ADR-0075).
  - `GET …/preview` (VIEWER) returns the latest preview, with `url = http://127.0.0.1:<port>/` only while RUNNING.
- **UI:** a **Live preview** card on web projects: **Start live preview**, then **Open the app** and **Stop**, with the time left. Failures are explained from the fixed codes.

## Consequences
- **People can use the real app in their browser,** on the machine that runs AgentFlow. The URL is localhost, so a remote deployment would need a reverse proxy (out of scope).
- **Verified on this machine with real Docker** (`test_preview_sandbox.py`): the page is served; from inside the app container, `http://example.com` and `host.docker.internal` are unreachable; stopping leaves no container, network or folder.
- **The app may write to its own copy** (for example a SQLite file). The copy is thrown away when the preview stops; the project workspace is never touched.
- **Preview starts share the execution queue.** On Windows (solo pool) a start waits behind a running job.
