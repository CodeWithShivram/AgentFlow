# Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| `dev.ps1 up` says Docker is not running | Docker Desktop stopped | Start Docker Desktop, wait until it is ready, run `up` again |
| `up` refuses to start | Another AgentFlow API, worker or web process is running | `scripts/dev.ps1 down`, then `up` |
| Sign-in works but pages show errors | API not ready | `scripts/dev.ps1 status`; check `scripts/dev.ps1 logs` |
| Project stuck in Planning, or shows **Stalled** | Worker or Beat not running | `scripts/dev.ps1 status`; restart with `scripts/dev.ps1 restart` |
| Integration run says **NOT_RUN** / sandbox unavailable | Docker is down or the sandbox images are missing | Start Docker; run `scripts/sandbox.ps1 build` |
| Live preview fails with "image missing" | The web or React sandbox image is not built | `scripts/sandbox.ps1 build` |
| Model calls fail with `KEY_INVALID` | The key is wrong or revoked | Replace the key under Settings → Model providers, then **Test** |
| Model calls fail with `KEY_QUOTA_EXHAUSTED` / `KEY_RATE_LIMITED` | The key is out of credit or rate limited | Add a second key below it (failover), or wait; the key rests and is retried automatically |
| "Every workspace model key is resting or disabled" | All the workspace's keys for that job are resting or disabled | Enable or add a key, or wait for the rest to end |
| "Model keys cannot be stored" | `MODEL_KEYS_MASTER_KEY` is not set | Generate one (`uv run python -m app.llm.keys new-master-key`), add it to `.env`, restart |
| Stored keys suddenly all show **Key rejected** | The master key changed | Restore the previous `MODEL_KEYS_MASTER_KEY`, or re-enter the keys |
| Port 3000 or 8010 is busy | Another program uses it | Stop that program; AgentFlow's ports are fixed by `dev.ps1` |
| Backend tests fail with database errors | PostgreSQL/Redis not running | `scripts/infra.ps1 up` |

Logs: `scripts/dev.ps1 logs` shows the last lines of the API, worker, Beat and web logs. Logs are JSON, with secrets redacted.
