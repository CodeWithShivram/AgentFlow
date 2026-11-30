# Low-Level Design — AgentFlow

*Version 1.0 · 2026-11-29 · Module-level design of the implementation at commit `2846b4e`. Paths are relative to `backend/app` unless noted.*

## 1. Module architecture

![Class diagram](../03_System_Architecture/diagrams/png/05_class_diagram.png)

### 1.1 Request path (API)
`main.create_app()` builds the FastAPI app. Middleware adds request ids and CORS; exception handlers render the standard error shape. The lifespan opens the async engine and Redis, and starts the autopilot task when `AUTOPILOT_POLL_SECONDS > 0`.

A route:
1. declares dependencies: `DbSession`, `CurrentPrincipal` and `workspace_role(min)`;
2. validates the body with a Pydantic schema (`schemas/*`);
3. calls one service function and returns its response model.

### 1.2 Services (examples)

| Service | Key functions |
|---|---|
| `workflows.py` | `create_workflow` (idempotent), `get_workflow`, `lock_for_change` (row lock + revision check), `user_transition`, plan-draft preview and confirmation, `update_ui_flows` |
| `transitions.py` | Async adapter over `workflows/engine.py`; `record_event` |
| `tasks.py` | `confirm_plan_draft` (errors block, warnings need acknowledgement, replace or append), task edits, dependency edits |
| `projects.py` | Integrations, applications, packages, partial packages, re-checks |
| `previews.py` | `start_preview`, `stop_preview`, `get_preview` (one active per project, 3 per workspace) |
| `model_keys.py` | Create, update, reorder, test request, delete (soft) |
| `autopilot.py` | `next_step` (pure), `advance`, `tick`, `run_forever` |
| `attention.py` | `reasons` (pure), `activities` (grouped counts), `workspace_summary` |
| `build_quality.py` | `summarize` (pure), `build_quality` (query) |
| `progress.py` | Weighted progress, milestones, time-remaining range with confidence |

### 1.3 Worker jobs (`worker/tasks.py`)
Every outbox event type maps to a Celery task (`EVENT_ROUTES`) and to the payload ids it needs (`REQUIRED_PAYLOAD`). A missing route or id is a permanent publish error. Jobs follow claim → work outside any transaction → finish:

| Event | Job |
|---|---|
| `workflow.analyze`, `workflow.plan` | `planning/analysis.py`, `planning/plan.py` |
| `task.dispatch` | `execution/runner.py` → agent runtime |
| `task.verify`, `task.evaluate` | `verification/job.py`, `verification/semantic.py` |
| `workflow.orchestrate` | `orchestration/job.py` (LangGraph) |
| `project.apply` | `projects/apply_job.py` |
| `project.integrate`, `project.recheck` | `projects/integration_job.py` |
| `project.package` | `projects/package_job.py` |
| `project.preview_start` / `stop` | `projects/preview_job.py` + `sandbox/preview.py` |
| `workflow.purge` | `projects/purge_job.py` |
| `model_key.test` | `llm/key_store.run_key_test` |

## 2. Important algorithms

### 2.1 Plan validation (`planning/schema.py`, `dag.py`; pure)
- **Plans:** version 1 (general) or 2 (software: `project` + per-task `file_scope`/`effort_points`).
- **DAG checks:** unique keys, references resolve, no cycles (topological check), reachability.
- **Software rules:** scopes never overlap; every shared file has exactly one owner; only Developer skills plus the profile's extra skills.

### 2.2 Scheduling (`workflows/engine._dispatch_waiting`)
`free = max_parallel_tasks − (QUEUED + IN_PROGRESS + dispatched in this transaction)`. READY tasks are ordered by `dispatch_order` (priority, then age), and at most `free` dispatch rows are written. The worker's claim enforces the limit again.

### 2.3 Agent selection (`agents/selection.py`, `RULES_VERSION`)
A pure, versioned ranking of eligible agents by skill match and measured factors. Unmeasured factors are reported as `not_scored`, never guessed. Each assignment stores an append-only `agent_selections` row.

### 2.4 Verification and rework
- **Deterministic checks** (`verification/deterministic.py`, versioned `VERIFIER`): output schema, one claim per criterion, deliverables, file scopes. Results are codes only.
- **Semantic evaluation:** a model judges criteria; only `decide` (platform rules) maps findings to an outcome.
- **Rework policy `retry/v1`:** retry the same agent, reassign once after two agent failures, otherwise escalate to people.

### 2.5 Integration fix groups (`projects/integration_rework.fix_groups`; pure)
1. The responsible tasks are the newest COMPLETED owners of the files named in the failing output (all owners if none is named).
2. If the output names files of both the tests' owner and a code owner, the test owners join one code owner, preferring the one with `ui_development`, else one owning no shared (setup) files. The result is one joint fix task with both scopes.
3. Rounds are bounded by `MAX_FIX_ROUNDS = 2` since the last resume.

### 2.6 Progress and estimate (`services/progress.py`)
- **Progress:** weighted by effort points. Only COMPLETED work counts. Integration adds 15% of the weight and packaging 5%.
- **Time remaining:** p25–p75 of observed seconds per effort point × 1.5, divided by parallelism, with a confidence label. No samples means no estimate.

### 2.7 Attention reasons (`services/attention.reasons`; pure)
Fixed codes from state: `OPEN_REQUESTS`, `PLANNING_FAILED`, `QUESTIONS`, `PLAN_READY`, `APPROVAL_NEEDED`, `READY_TO_START`, `NO_AGENT`, `TASKS_NEED_PEOPLE`, `PAUSED`, `BLOCKED`, `STALLED`.
- **STALLED** means: running, or planning with a job pending; nothing in flight (no task in flight, unpublished outbox row or running check); and no event for 15 minutes.
- Waiting steps are left out while the autopilot is on.

### 2.8 Model gateway (`llm/gateway.py`)

![Model failover](../03_System_Architecture/diagrams/png/06c_sequence_model_failover.png)

1. **Job:** `request.profile` names the job (planning, building, fixing, reviewing).
2. **Keys:** `KeyStore.chain(workspace, job)` returns the keys used for that job, then the all-jobs keys (enabled, not resting, decrypted). `configured` is true when any key covers the job; then only workspace keys are used.
3. **Each key:**
   - `KeyFailureError` (rate limited, out of credit, invalid, model not found): record the attempt, rest the key (`rest_until`: the provider's Retry-After capped at 15 min, else 1 min / 1 h / 24 h), try the next key;
   - `TransientModelError`: retry the same key (`MODEL_TRANSIENT_RETRIES`, 2 s backoff), then the next;
   - any other error: fail the call (no failover).
4. **Without workspace keys:** the platform key with `MODEL_JOB_MODELS[job]` or `MODEL_NAME`, retries, then `MODEL_FALLBACK_NAME`.
5. **Recording:** every attempt writes `llm_usage` with the serving provider, model, `credential_id`, tokens and cost.

### 2.9 Key encryption (`llm/keys.py`)
AES-256-GCM under `MODEL_KEYS_MASTER_KEY`, with a 12-byte random nonce. The associated data is `agentflow-model-key:v1:<workspace>:<row>:<provider>`. The stored value is `v1:` + base64url(nonce‖ciphertext). The API encrypts only; workers decrypt per call.

### 2.10 Packaging (`projects/packaging.py`)
Git-tracked files only, then a denylist, a secret scan (any hit fails the package) and size limits. The archive is built with fixed timestamps and re-verified, with a manifest and build report (checks, tasks, setup, run guide, changes).

## 3. Business logic workflows

![Project build sequence](../03_System_Architecture/diagrams/png/06a_sequence_project_build.png)

**Autopilot (`autopilot.next_step`):**
- **PENDING:** move to PLANNING.
- **PLANNING:** stop if planning failed; send for approval once the plan is confirmed; confirm a READY plan; stop for questions (analysis READY, plan not requested); otherwise wait.
- **AWAITING_APPROVAL:** approve if the person is an admin; otherwise wait.
- **READY:** move to RUNNING.
- **Anything else:** stop (DONE).

## 4. Database interactions
- **Sessions:** the API uses `AsyncSession` (`autoflush=False`, explicit commits) and sets `app.user_id` per transaction. Workers use a sync `Session` as the platform role.
- **Repositories** own queries; every query filters by `workspace_id`.
- **Locks:** `lock_for_change` uses `SELECT … FOR UPDATE` plus the `revision`. `populate_existing` is never used on rows already changed in the transaction.
- **No ORM relationships:** parents are flushed before inserting children that reference them.

## 5. API interactions
The frontend's typed client (`frontend/lib/api/endpoints.ts`, `client.ts`):
- sends cookies and `X-CSRF-Token`;
- refreshes once on 401, with a cross-tab lock;
- maps the error shape to typed errors.

TanStack Query caches per workspace and polls where work is live (project page, previews, key tests).

## 6. Error-handling strategy
- **Expected errors** subclass `AppError` (status, stable `code`, safe message, `details`) and are rendered as `{"error": {...}, "request_id"}`.
- **Validation errors** list locations and messages but never submitted values.
- **Unexpected exceptions** return 500 with a generic message; details are logged with redaction, never returned.
- **Workers** record fixed codes (for example `SANDBOX_UNAVAILABLE`, `KEY_QUOTA_EXHAUSTED`) and never store provider or agent text in error fields.

## 7. Validation strategy
- **Input:** Pydantic models with strict types, lengths, patterns and model validators.
- **Database:** check constraints for state rules; triggers for immutability and completion.
- **Model output:** a schema (`response_format`) plus full Pydantic validation, with one corrective retry naming issue codes only.
- **Plans:** schema + DAG + software rules (pure modules shared by the API and workers).

## 8. Authentication and authorisation flows

![Login sequence](../03_System_Architecture/diagrams/png/06b_sequence_login.png)

1. **Login:** rate limit (by IP and account) → Argon2id verify → session row + hashed refresh token → cookies (access HttpOnly, refresh HttpOnly with a restricted path, CSRF readable).
2. **Each request:** decode the access JWT (active key id), check the session is not revoked, load the principal, then `workspace_role(min)` (404 for non-members, 403 if the role is too low). The transaction sets `app.user_id` so RLS filters rows.
3. **Refresh:** rotate the refresh token; reuse of a rotated token revokes the session.
