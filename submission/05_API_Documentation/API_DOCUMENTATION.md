# AgentFlow — API Documentation

*Generated 2026-11-29 from the application's OpenAPI schema by `submission/tools/generate_reference_docs.py`. The schema itself is in [`openapi.json`](openapi.json); a running API also serves it at `/openapi.json` with interactive docs at `/docs` (non-production).*

**81 paths, 97 operations**, all under the base path `/api/v1`.

## Conventions

| Topic | Rule |
|---|---|
| Base URL (local) | `http://localhost:8010/api/v1` |
| Authentication | Cookie-only: `POST /auth/login` sets HttpOnly access and refresh cookies plus a readable CSRF cookie. Tokens never appear in bodies. |
| CSRF | Unsafe methods (POST, PUT, PATCH, DELETE) need an allowed `Origin` and the header `X-CSRF-Token` equal to the `agentflow_csrf` cookie. |
| Authorization | Workspace routes check the caller's role in the path's workspace; non-members get **404** (the workspace's existence is not revealed). |
| Idempotency | `POST /workspaces/{id}/workflows` accepts `Idempotency-Key` (replays the first response). |
| Optimistic concurrency | Changes to workflows, tasks and agents carry a `revision`; a stale one returns **409** `*_REVISION_CONFLICT`. |
| Errors | `{"error": {"code", "message", "request_id", "details"}}`. Codes are stable; messages are safe; submitted values are never echoed. |
| Request ids | Every response has `X-Request-ID`. |
| Pagination | List endpoints take `limit` and `offset` and return `{items, total, limit, offset}`. |

### Common status codes

| Status | Meaning |
|---|---|
| 200 / 201 / 202 / 204 | Success / created / accepted (queued for a worker) / no content |
| 401 | Not signed in, or the session expired |
| 403 | Signed in, but the role is too low, or CSRF/Origin failed |
| 404 | Not found, or not a member of the workspace |
| 409 | Conflict: wrong state, stale revision, limit reached |
| 422 | Validation failed (`details` lists locations and messages, never values) |
| 429 | Rate limited (authentication endpoints) |

### Example

```bash
# Sign in (stores cookies), then create a software project.
curl -c jar -b jar -H 'Origin: http://localhost:3000' -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"<password>"}' http://localhost:8010/api/v1/auth/login
CSRF=$(grep agentflow_csrf jar | awk '{print $7}')
curl -b jar -H 'Origin: http://localhost:3000' -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' \
  -d '{"prompt":"Build a React tip calculator.","kind":"SOFTWARE_PROJECT"}' \
  http://localhost:8010/api/v1/workspaces/<workspace_id>/workflows
```

## Endpoints by area

### Agents (13)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/agent-catalog` | Session (any signed-in user) | Agent Catalog |
| GET | `/api/v1/workspaces/{workspace_id}/agent-proposals` | Session + workspace role ≥ VIEWER | List Proposals |
| POST | `/api/v1/workspaces/{workspace_id}/agent-proposals` | Session + workspace role ≥ MEMBER | Submit Proposal |
| POST | `/api/v1/workspaces/{workspace_id}/agent-proposals/{proposal_id}/approve` | Session + workspace role ≥ ADMIN | Approve Proposal |
| POST | `/api/v1/workspaces/{workspace_id}/agent-proposals/{proposal_id}/reject` | Session + workspace role ≥ ADMIN | Reject Proposal |
| GET | `/api/v1/workspaces/{workspace_id}/agents` | Session + workspace role ≥ VIEWER | List Agents |
| POST | `/api/v1/workspaces/{workspace_id}/agents` | Session + workspace role ≥ ADMIN | Create Agent |
| GET | `/api/v1/workspaces/{workspace_id}/agents/{agent_id}` | Session + workspace role ≥ VIEWER | Get Agent |
| PATCH | `/api/v1/workspaces/{workspace_id}/agents/{agent_id}` | Session + workspace role ≥ ADMIN | Update Agent |
| POST | `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/activate` | Session + workspace role ≥ ADMIN | Activate Agent |
| POST | `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/deactivate` | Session + workspace role ≥ ADMIN | Deactivate Agent |
| POST | `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/publish` | Session + workspace role ≥ ADMIN | Publish Agent |
| GET | `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/versions` | Session + workspace role ≥ VIEWER | List Agent Versions |

#### GET `/api/v1/agent-catalog`

The capabilities, categories and tools an agent configuration may use (platform policy,
the same for every workspace). Read-only.

- **Access:** Session (any signed-in user)
- **Responses:** 200 → `AgentCatalogResponse`

#### GET `/api/v1/workspaces/{workspace_id}/agent-proposals`

List Proposals

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `status` (query), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_ProposalResponse_`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/agent-proposals`

Submit Proposal

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workspace_id` (path, required)
- **Request body:** `ProposalCreateRequest`
- **Responses:** 201 → `ProposalResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/agent-proposals/{proposal_id}/approve`

Registers the agent with version 1, INACTIVE. Activation is a separate action.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `proposal_id` (path, required), `workspace_id` (path, required)
- **Request body:** `ProposalDecisionRequest`
- **Responses:** 200 → `ProposalResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/agent-proposals/{proposal_id}/reject`

Reject Proposal

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `proposal_id` (path, required), `workspace_id` (path, required)
- **Request body:** `ProposalDecisionRequest`
- **Responses:** 200 → `ProposalResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/agents`

The workspace's agents plus the built-in specialists.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `status` (query), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_AgentResponse_`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/agents`

Creates an INACTIVE agent with a draft configuration (no published version yet).

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workspace_id` (path, required)
- **Request body:** `AgentCreateRequest`
- **Responses:** 201 → `AgentResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/agents/{agent_id}`

Get Agent

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `agent_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `AgentResponse`; 422 → `HTTPValidationError`

#### PATCH `/api/v1/workspaces/{workspace_id}/agents/{agent_id}`

Edits name/category/description and the draft. Requires the current `revision`.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `agent_id` (path, required), `workspace_id` (path, required)
- **Request body:** `AgentUpdateRequest`
- **Responses:** 200 → `AgentResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/activate`

Activate Agent

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `agent_id` (path, required), `workspace_id` (path, required)
- **Request body:** `RevisionRequest`
- **Responses:** 200 → `AgentResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/deactivate`

Deactivate Agent

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `agent_id` (path, required), `workspace_id` (path, required)
- **Request body:** `RevisionRequest`
- **Responses:** 200 → `AgentResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/publish`

Snapshots the draft as the next immutable version and makes it active.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `agent_id` (path, required), `workspace_id` (path, required)
- **Request body:** `RevisionRequest`
- **Responses:** 201 → `AgentVersionResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/agents/{agent_id}/versions`

Published versions, newest first.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `agent_id` (path, required), `workspace_id` (path, required), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_AgentVersionResponse_`; 422 → `HTTPValidationError`

### Analytics (7)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/workspaces/{workspace_id}/analytics/agents` | Session + workspace role ≥ VIEWER | Agents |
| GET | `/api/v1/workspaces/{workspace_id}/analytics/builds` | Session + workspace role ≥ VIEWER | Build Quality |
| GET | `/api/v1/workspaces/{workspace_id}/analytics/costs` | Session + workspace role ≥ VIEWER | Costs |
| GET | `/api/v1/workspaces/{workspace_id}/analytics/metrics` | Session + workspace role ≥ VIEWER | Metrics |
| GET | `/api/v1/workspaces/{workspace_id}/analytics/overview` | Session + workspace role ≥ VIEWER | Overview |
| GET | `/api/v1/workspaces/{workspace_id}/analytics/tokens` | Session + workspace role ≥ VIEWER | Tokens |
| GET | `/api/v1/workspaces/{workspace_id}/analytics/workflows/{workflow_id}` | Session + workspace role ≥ VIEWER | Workflow |

#### GET `/api/v1/workspaces/{workspace_id}/analytics/agents`

Per agent; calls no agent made are grouped as "platform" by purpose.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `from` (query), `to` (query), `limit` (query)
- **Responses:** 200 → `CostBreakdownResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/analytics/builds`

How often software projects passed their checks the first time, and the fix rounds the
others needed, per stack (ADR-0083). Rates carry numerator and denominator.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `days` (query)
- **Responses:** 200 → `BuildQualityResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/analytics/costs`

Calls, tokens and costs per group; actual, estimated and mock costs stay apart.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `group_by` (query), `workflow_id` (query), `from` (query), `to` (query), `limit` (query), `tz` (query)
- **Responses:** 200 → `CostBreakdownResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/analytics/metrics`

Latency, retry and failure metrics (ADR-0043): each rate with its numerator and
denominator, each distribution with its sample count; null when nothing was measured.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `from` (query), `to` (query)
- **Responses:** 200 → `MetricsResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/analytics/overview`

Model calls, tokens and costs in the range, with how many workflows and agents used them.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `from` (query), `to` (query)
- **Responses:** 200 → `OverviewResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/analytics/tokens`

Calls and tokens per group; days are cut in `tz` (UTC by default).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `group_by` (query), `workflow_id` (query), `from` (query), `to` (query), `limit` (query), `tz` (query)
- **Responses:** 200 → `TokenBreakdownResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/analytics/workflows/{workflow_id}`

One workflow's whole history by task, agent and model.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required), `limit` (query)
- **Responses:** 200 → `WorkflowAnalyticsResponse`; 422 → `HTTPValidationError`

### Artifacts (4)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts` | Session + workspace role ≥ VIEWER | List Artifacts |
| DELETE | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts/{artifact_id}` | Session + workspace role ≥ ADMIN | Delete Artifact |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts/{artifact_id}` | Session + workspace role ≥ VIEWER | Get Artifact |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts/{artifact_id}/download` | Session + workspace role ≥ VIEWER | Download Artifact |

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts`

The workflow's available artifacts, newest first (at most 200).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → array of `ArtifactResponse`; 422 → `HTTPValidationError`

#### DELETE `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts/{artifact_id}`

Deletes the stored file; the record stays as DELETED history.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workflow_id` (path, required), `artifact_id` (path, required), `workspace_id` (path, required)
- **Responses:** 204 → —; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts/{artifact_id}`

Get Artifact

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `artifact_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `ArtifactResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/artifacts/{artifact_id}/download`

Download Artifact

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `artifact_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → —; 422 → `HTTPValidationError`

### Auth (5)

| Method | Path | Access | Summary |
|---|---|---|---|
| POST | `/api/v1/auth/login` | Public | Login |
| POST | `/api/v1/auth/logout` | Public | Logout |
| GET | `/api/v1/auth/me` | Session (any signed-in user) | Me |
| POST | `/api/v1/auth/refresh` | Public | Refresh |
| POST | `/api/v1/auth/register` | Public | Register |

#### POST `/api/v1/auth/login`

Login

- **Access:** Public
- **Request body:** `LoginRequest`
- **Responses:** 200 → `SessionResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/auth/logout`

Revokes the session and every token in it, then clears the cookies. Idempotent.

- **Access:** Public
- **Responses:** 204 → —

#### GET `/api/v1/auth/me`

Me

- **Access:** Session (any signed-in user)
- **Responses:** 200 → `MeResponse`

#### POST `/api/v1/auth/refresh`

Rotates the refresh token (cookie) and issues a new access token.

- **Access:** Public
- **Responses:** 200 → `SessionResponse`

#### POST `/api/v1/auth/register`

Creates the account, a personal workspace with the caller as OWNER, and a session.

- **Access:** Public
- **Request body:** `RegisterRequest`
- **Responses:** 201 → `SessionResponse`; 422 → `HTTPValidationError`

### Health (4)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/health/db` | Public | Database |
| GET | `/api/v1/health/live` | Public | Live |
| GET | `/api/v1/health/ready` | Public | Ready |
| GET | `/api/v1/health/redis` | Public | Redis |

#### GET `/api/v1/health/db`

Database

- **Access:** Public
- **Responses:** 200 → `DependencyHealthResponse`; 503 → —

#### GET `/api/v1/health/live`

Process is running. Does not touch dependencies.

- **Access:** Public
- **Responses:** 200 → `LivenessResponse`

#### GET `/api/v1/health/ready`

Ready to serve traffic: every dependency is reachable.

- **Access:** Public
- **Responses:** 200 → `ReadinessResponse`; 503 → —

#### GET `/api/v1/health/redis`

Redis

- **Access:** Public
- **Responses:** 200 → `DependencyHealthResponse`; 503 → —

### Interventions (6)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/workspaces/{workspace_id}/approvals` | Session + workspace role ≥ ADMIN | List Approvals |
| GET | `/api/v1/workspaces/{workspace_id}/interventions` | Session + workspace role ≥ VIEWER | List Interventions |
| GET | `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}` | Session + workspace role ≥ VIEWER | Get Intervention |
| POST | `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}/answer` | Session + workspace role ≥ MEMBER | Answer Intervention |
| POST | `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}/approve` | Session + workspace role ≥ ADMIN | Approve Intervention |
| POST | `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}/reject` | Session + workspace role ≥ ADMIN | Reject Intervention |

#### GET `/api/v1/workspaces/{workspace_id}/approvals`

The workspace's approval decisions, newest first (ADMIN, ADR-0038): who decided, in which
role, what exactly (fingerprint) and for which attempt.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workspace_id` (path, required), `workflow_id` (query), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_ApprovalDecisionResponse_`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/interventions`

The workspace's requests, newest first.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `status` (query), `workflow_id` (query), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_InterventionResponse_`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}`

Get Intervention

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `intervention_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `InterventionResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}/answer`

Answers a clarification; the answer reaches the next plan or replan draft.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `intervention_id` (path, required), `workspace_id` (path, required)
- **Request body:** `AnswerRequest`
- **Responses:** 200 → `InterventionResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}/approve`

Approve Intervention

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `intervention_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `InterventionResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/interventions/{intervention_id}/reject`

Rejects; for an agent's request, `then` chooses a retry without the action or a stop.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `intervention_id` (path, required), `workspace_id` (path, required)
- **Request body:** `RejectRequest` or `null`
- **Responses:** 200 → `InterventionResponse`; 422 → `HTTPValidationError`

### Model Keys (6)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/workspaces/{workspace_id}/model-keys` | Session + workspace role ≥ ADMIN | List Keys |
| POST | `/api/v1/workspaces/{workspace_id}/model-keys` | Session + workspace role ≥ ADMIN | Create Key |
| POST | `/api/v1/workspaces/{workspace_id}/model-keys/order` | Session + workspace role ≥ ADMIN | Reorder Keys |
| DELETE | `/api/v1/workspaces/{workspace_id}/model-keys/{key_id}` | Session + workspace role ≥ ADMIN | Delete Key |
| PATCH | `/api/v1/workspaces/{workspace_id}/model-keys/{key_id}` | Session + workspace role ≥ ADMIN | Update Key |
| POST | `/api/v1/workspaces/{workspace_id}/model-keys/{key_id}/test` | Session + workspace role ≥ ADMIN | Test Key |

#### GET `/api/v1/workspaces/{workspace_id}/model-keys`

The workspace's keys in the order calls try them, with hints only.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workspace_id` (path, required)
- **Responses:** 200 → `ModelKeysResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/model-keys`

Adds a key at the end of the order. The key is encrypted at once and never shown again.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workspace_id` (path, required)
- **Request body:** `ModelKeyCreate`
- **Responses:** 201 → `ModelKeyResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/model-keys/order`

Sets the order calls try the keys in: every key of the workspace, once.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workspace_id` (path, required)
- **Request body:** `ModelKeyOrder`
- **Responses:** 200 → array of `ModelKeyResponse`; 422 → `HTTPValidationError`

#### DELETE `/api/v1/workspaces/{workspace_id}/model-keys/{key_id}`

Deletes the key (its encrypted value is wiped; usage history still names it).

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `key_id` (path, required), `workspace_id` (path, required)
- **Responses:** 204 → —; 422 → `HTTPValidationError`

#### PATCH `/api/v1/workspaces/{workspace_id}/model-keys/{key_id}`

Renames, changes the model, enables or disables, or replaces the key.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `key_id` (path, required), `workspace_id` (path, required)
- **Request body:** `ModelKeyUpdate`
- **Responses:** 200 → `ModelKeyResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/model-keys/{key_id}/test`

Queues one tiny real call with this key; the result appears on the key.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `key_id` (path, required), `workspace_id` (path, required)
- **Responses:** 202 → `ModelKeyResponse`; 422 → `HTTPValidationError`

### Pricing (1)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/pricing` | Session (any signed-in user) | Current Pricing |

#### GET `/api/v1/pricing`

The price list in force now. Prices are the providers', the same for every workspace.

- **Access:** Session (any signed-in user)
- **Responses:** 200 → `PricingResponse`

### Projects (9)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/integrations` | Session + workspace role ≥ VIEWER | List Integrations |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/integrations/recheck` | Session + workspace role ≥ MEMBER | Request Recheck |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/packages` | Session + workspace role ≥ VIEWER | List Packages |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/packages` | Session + workspace role ≥ ADMIN | Request Package |
| DELETE | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/preview` | Session + workspace role ≥ MEMBER | Stop Preview |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/preview` | Session + workspace role ≥ VIEWER | Get Preview |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/preview` | Session + workspace role ≥ MEMBER | Start Preview |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/progress` | Session + workspace role ≥ VIEWER | Get Progress |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/workspace-applications` | Session + workspace role ≥ VIEWER | List Workspace Applications |

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/integrations`

Integration gate runs, newest first (at most 100).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → array of `IntegrationResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/integrations/recheck`

Re-runs a completed project's checks with the current check rules (ADR-0068). The run
is listed with the integrations as a re-check; it never changes the project or its packages.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 202 → —; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/packages`

Packaging attempts, newest first. Download archives via the artifacts API.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → array of `PackageResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/packages`

Queues a package of the project's current commit (ADMIN). Labelled PARTIAL unless that
commit passed the integration gate; verified projects are packaged automatically.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 202 → —; 422 → `HTTPValidationError`

#### DELETE `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/preview`

Stops the project's live preview (MEMBER).

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `PreviewResponse` or `null`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/preview`

The project's latest live preview (ADR-0078), or null.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `PreviewResponse` or `null`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/preview`

Starts a live preview of a web project whose build has stopped (MEMBER). It runs on this
machine, isolated from the internet and the host, and stops by itself after 15 minutes.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 202 → `PreviewResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/progress`

Phase, weighted verified progress and a time-remaining range with its confidence.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `ProgressResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/workspace-applications`

Accepted attempts applied (or not) to the project workspace, newest first.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → array of `WorkspaceApplicationResponse`; 422 → `HTTPValidationError`

### Workflows (36)

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/workspaces/{workspace_id}/workflows` | Session + workspace role ≥ VIEWER | List Workflows |
| POST | `/api/v1/workspaces/{workspace_id}/workflows` | Session + workspace role ≥ MEMBER | Create Workflow |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/attention` | Session + workspace role ≥ VIEWER | Project Attention |
| DELETE | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}` | Session + workspace role ≥ ADMIN | Delete Workflow |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}` | Session + workspace role ≥ VIEWER | Get Workflow |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/analysis` | Session + workspace role ≥ MEMBER | Retry Analysis |
| DELETE | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/autopilot` | Session + workspace role ≥ MEMBER | Stop Autopilot |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/autopilot` | Session + workspace role ≥ MEMBER | Start Autopilot |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/cancel` | Session + workspace role ≥ MEMBER | Cancel Workflow |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/changes` | Session + workspace role ≥ MEMBER | Create Change |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/costs` | Session + workspace role ≥ VIEWER | Workflow Costs |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/events` | Session + workspace role ≥ VIEWER | List Events |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/failed-jobs` | Session + workspace role ≥ VIEWER | List Failed Jobs |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/failed-jobs/{event_id}/retry` | Session + workspace role ≥ ADMIN | Retry Failed Job |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts` | Session + workspace role ≥ VIEWER | List Plan Drafts |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts` | Session + workspace role ≥ MEMBER | Regenerate Plan |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts/{version}` | Session + workspace role ≥ VIEWER | Preview Plan Draft |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts/{version}/confirm` | Session + workspace role ≥ MEMBER | Confirm Plan Draft |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/replan` | Session + workspace role ≥ MEMBER | Request Replan |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/report` | Session + workspace role ≥ VIEWER | Workflow Report |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/start` | Session + workspace role ≥ MEMBER | Start Workflow |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks` | Session + workspace role ≥ VIEWER | List Tasks |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks` | Session + workspace role ≥ MEMBER | Create Task |
| DELETE | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}` | Session + workspace role ≥ MEMBER | Remove Task |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}` | Session + workspace role ≥ VIEWER | Get Task |
| PATCH | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}` | Session + workspace role ≥ MEMBER | Update Task |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/agent-selections` | Session + workspace role ≥ VIEWER | List Agent Selections |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/agent-suggestions` | Session + workspace role ≥ VIEWER | Suggest Agents |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/assign` | Session + workspace role ≥ MEMBER | Assign Agent |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/cancel` | Session + workspace role ≥ MEMBER | Cancel Task |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/dependencies` | Session + workspace role ≥ MEMBER | Add Dependency |
| DELETE | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/dependencies/{depends_on_task_id}` | Session + workspace role ≥ MEMBER | Remove Dependency |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/executions` | Session + workspace role ≥ VIEWER | List Executions |
| GET | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/verification` | Session + workspace role ≥ VIEWER | List Verifications |
| POST | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/transitions` | Session + workspace role ≥ MEMBER | Transition Workflow |
| PATCH | `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/ui-flows` | Session + workspace role ≥ MEMBER | Update Ui Flows |

#### GET `/api/v1/workspaces/{workspace_id}/workflows`

Workflows of the workspace, newest first; `base_workflow_id` lists a project's changes.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `status` (query), `kind` (query), `base_workflow_id` (query), `q` (query), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_WorkflowResponse_`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows`

Creates a PENDING workflow. Send `Idempotency-Key` to make retries safe.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workspace_id` (path, required), `Idempotency-Key` (header)
- **Request body:** `WorkflowCreateRequest`
- **Responses:** 201 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/attention`

Why active software projects need a person, or have stalled (ADR-0081): fixed codes per
project id; projects with nothing to report are left out.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required)
- **Responses:** 200 → `object`; 422 → `HTTPValidationError`

#### DELETE `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}`

Deletes a finished, cancelled or never-started workflow (ADR-0058). Its files are purged
by a worker; usage and audit history stay.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required), `revision` (query, required)
- **Responses:** 204 → —; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}`

Get Workflow

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/analysis`

Requests the prompt analysis again after it failed (Step 2.2). It runs in a worker;
poll the workflow or its events for the result.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### DELETE `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/autopilot`

Stops "Build it for me"; the project stays where it is.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/autopilot`

Server-side "Build it for me" (ADR-0077): the API plans, confirms, approves (admins only)
and starts this new software project as you, even with the page closed.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/cancel`

Cancels the workflow and every unfinished task (handoff endpoint).

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Request body:** `RevisionReasonRequest`
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/changes`

Starts a change project for a completed software project (ADR-0059): a new PENDING project
that builds on the base's verified code. Send `Idempotency-Key` to make retries safe.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required), `Idempotency-Key` (header)
- **Request body:** `ChangeRequest`
- **Responses:** 201 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/costs`

The workflow's model calls, tokens and costs by basis (actual, estimated and mock are
never added together), its budget status, and whether every stored cost still matches its
price snapshot (ADR-0040).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowCostsResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/events`

Append-only history in order. Continue with `after=<last_sequence>`. Optionally one
task's events, or one category's: status, planning, verification, people, recovery.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required), `after` (query), `limit` (query), `task_id` (query), `category` (query)
- **Responses:** 200 → `EventPage`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/failed-jobs`

Background jobs of this workflow the relay gave up on, newest first (ADR-0027).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `FailedJobList`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/failed-jobs/{event_id}/retry`

Requeues a failed job with fresh attempts (ADMIN). Safe: consumers deduplicate.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workflow_id` (path, required), `event_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `FailedJobResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts`

Generated plan drafts, newest first (Step 2.3). Summaries only.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `PlanDraftList`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts`

Requests a new plan draft from the current analysis. It runs in a worker.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts/{version}`

One plan draft with its DAG validation: stages and issues (Step 2.4).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `version` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `PlanDraftPreview`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/plan-drafts/{version}/confirm`

Turns a plan draft into the workflow's tasks and dependencies (Step 2.5). Requires the
workflow's `revision`; drafts with errors are refused and warnings must be acknowledged.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `version` (path, required), `workspace_id` (path, required)
- **Request body:** `PlanConfirmRequest`
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/replan`

Requests a draft of the remaining work of a paused or blocked workflow (ADR-0033). It
runs in a worker; confirming the draft replaces the unfinished tasks.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/report`

The execution report (ADR-0042), composed from stored records; `final` is false while the
workflow is still in progress.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `WorkflowReport`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/start`

READY -> RUNNING (handoff endpoint).

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Request body:** `RevisionReasonRequest`
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks`

List Tasks

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_TaskResponse_`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks`

Create Task

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Request body:** `TaskCreateRequest`
- **Responses:** 201 → `TaskResponse`; 422 → `HTTPValidationError`

#### DELETE `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}`

Removes the task from the plan (kept as CANCELLED history).

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required), `revision` (query, required)
- **Responses:** 204 → —; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}`

Get Task

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `TaskResponse`; 422 → `HTTPValidationError`

#### PATCH `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}`

Update Task

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Request body:** `TaskUpdateRequest`
- **Responses:** 200 → `TaskResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/agent-selections`

Why each assigned agent was chosen, newest first (ADR-0023).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `AgentSelectionList`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/agent-suggestions`

Every ACTIVE agent ranked for the task by the selection rules, with the reason for each
factor (ADR-0023). Suggestions only: members still choose and assign.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `AgentSuggestionList`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/assign`

Assigns an ACTIVE agent; the task pins that agent's current published version.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Request body:** `AssignRequest`
- **Responses:** 200 → `TaskResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/cancel`

Cancel Task

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Request body:** `RevisionReasonRequest`
- **Responses:** 200 → `TaskResponse`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/dependencies`

Add Dependency

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Request body:** `DependencyRequest`
- **Responses:** 201 → `TaskResponse`; 422 → `HTTPValidationError`

#### DELETE `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/dependencies/{depends_on_task_id}`

Remove Dependency

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `depends_on_task_id` (path, required), `workspace_id` (path, required)
- **Responses:** 204 → —; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/executions`

Every attempt of the task, oldest first, with the exact agent version it used.

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `ExecutionList`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/tasks/{task_id}/verification`

Platform verification results of the task's attempts, newest first (ADR-0030).

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workflow_id` (path, required), `task_id` (path, required), `workspace_id` (path, required)
- **Responses:** 200 → `VerificationList`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/transitions`

Requests a status change. Only transitions a user may perform are accepted; approving a
plan and unblocking need ADMIN.

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Request body:** `WorkflowTransitionRequest`
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

#### PATCH `/api/v1/workspaces/{workspace_id}/workflows/{workflow_id}/ui-flows`

Replaces a web project's planned user flows (ADR-0070): before the build runs, or while
it is paused or blocked (resuming then re-runs the checks with them).

- **Access:** Session + workspace role ≥ MEMBER
- **Parameters:** `workflow_id` (path, required), `workspace_id` (path, required)
- **Request body:** `FlowsUpdateRequest`
- **Responses:** 200 → `WorkflowResponse`; 422 → `HTTPValidationError`

### Workspaces (6)

| Method | Path | Access | Summary |
|---|---|---|---|
| POST | `/api/v1/invitations/accept` | Session (any signed-in user) | Accept Invitation |
| GET | `/api/v1/workspaces` | Session (any signed-in user) | List Workspaces |
| GET | `/api/v1/workspaces/{workspace_id}` | Session + workspace role ≥ VIEWER | Get Workspace |
| GET | `/api/v1/workspaces/{workspace_id}/failed-jobs` | Session + workspace role ≥ ADMIN | List Workspace Failed Jobs |
| POST | `/api/v1/workspaces/{workspace_id}/invitations` | Session + workspace role ≥ ADMIN | Create Invitation |
| GET | `/api/v1/workspaces/{workspace_id}/members` | Session + workspace role ≥ VIEWER | List Members |

#### POST `/api/v1/invitations/accept`

Joins the workspace. The invitation must be addressed to the caller's email.

- **Access:** Session (any signed-in user)
- **Request body:** `InvitationAcceptRequest`
- **Responses:** 200 → `AcceptedMembershipResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces`

Workspaces the caller belongs to.

- **Access:** Session (any signed-in user)
- **Parameters:** `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_WorkspaceResponse_`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}`

Get Workspace

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required)
- **Responses:** 200 → `WorkspaceResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/failed-jobs`

Every background job of the workspace the relay gave up on (ADMIN, ADR-0027).

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workspace_id` (path, required), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_FailedJobResponse_`; 422 → `HTTPValidationError`

#### POST `/api/v1/workspaces/{workspace_id}/invitations`

ADMIN or OWNER. Owners may invite ADMIN, MEMBER or VIEWER; admins MEMBER or VIEWER.

- **Access:** Session + workspace role ≥ ADMIN
- **Parameters:** `workspace_id` (path, required)
- **Request body:** `InvitationCreateRequest`
- **Responses:** 201 → `InvitationCreatedResponse`; 422 → `HTTPValidationError`

#### GET `/api/v1/workspaces/{workspace_id}/members`

List Members

- **Access:** Session + workspace role ≥ VIEWER
- **Parameters:** `workspace_id` (path, required), `limit` (query), `offset` (query)
- **Responses:** 200 → `Page_MemberResponse_`; 422 → `HTTPValidationError`

## Schemas

158 request and response models. Field-level definitions (types, limits, enums) are in [`openapi.json`](openapi.json) under `components.schemas`.

| Schema | Fields |
|---|---|
| `AcceptanceCriterion` | description, id |
| `AcceptedMembershipResponse` | role, workspace_id, workspace_name |
| `AgentCatalogResponse` | capabilities, categories, tools |
| `AgentConfiguration` | capabilities, input_schema_version, limits, model, output_schema_version, schema_version, system_instruction_ref, tools |
| `AgentCreateRequest` | category, configuration, description, name |
| `AgentProposalStatus` | — |
| `AgentResponse` | active_version, category, created_at, description, draft_configuration, has_unpublished_changes, id, is_builtin, name, revision, status, updated_at, workspace_id |
| `AgentSelectionList` | items |
| `AgentSelectionResponse` | agent_id, agent_version_id, candidate_count, created_at, decided_by_user_id, eligible, factors, id, rank, rules_version, score, top_agent_id |
| `AgentStatus` | — |
| `AgentSuggestion` | agent_id, agent_name, agent_version, agent_version_id, eligible, factors, rank, score |
| `AgentSuggestionList` | items, rules_version |
| `AgentUpdateRequest` | category, configuration, description, name, revision |
| `AgentVersionResponse` | agent_id, configuration, created_at, created_by, id, version |
| `AnalysisStatus` | — |
| `AnswerRequest` | answer |
| `ApprovalDecisionResponse` | action_fingerprint, by_workflow_creator, decided_at, decided_by_user_id, decided_role, decision, execution_id, expired, id, intervention_id, note, requested_action, required_role, subject, task_id, then, workflow_id, workflow_prompt |
| `ApprovalRecord` | action_fingerprint, by_workflow_creator, decided_at, decided_by_user_id, decided_role, decision, expired, note, required_role, then |
| `ArtifactKind` | — |
| `ArtifactResponse` | created_at, execution_id, filename, id, kind, media_type, sha256, size_bytes, task_id, workflow_id |
| `AssignRequest` | agent_id, revision |
| `AttemptGroup` | attempts, duration, failure_rate, key, label, retry_rate |
| `AttemptMetrics` | by_agent, by_status, duration, failure_rate, finished, in_flight, retry_rate |
| `AutonomyPolicy` | — |
| `BreakdownRow` | cached_input_tokens, calls, costs, input_tokens, key, label, output_tokens, unpriced_calls |
| `BudgetStatus` | comparable, counted_spend, currency, limit, reached |
| `BuildQualityResponse` | days, overall, stacks |
| `CatalogTool` | available_in_phase_1, description, name, risk, usable_now |
| `ChangeRequest` | prompt |
| `CostBreakdownResponse` | group_by, range, rows, time_zone, totals, truncated |
| `CostByCurrency` | actual, currency, estimated, mock |
| `CostTotals` | actual, currency, estimated, mock |
| `DependencyHealthResponse` | status |
| `DependencyRequest` | depends_on_task_id |
| `Distribution` | max, mean, p50, p95, samples, unit |
| `Estimate` | confidence, explanation, high_seconds, low_seconds, samples |
| `EventPage` | items, last_sequence |
| `ExecutionLimits` | max_tokens_per_task, timeout_seconds |
| `ExecutionList` | items |
| `ExecutionResponse` | agent_id, agent_version, agent_version_id, attempt_number, completed_at, error_code, error_summary, id, result_summary, rework_instructions, started_at, status, submission, task_id, tool_invocations, verifications |
| `ExecutionStatus` | — |
| `FailedJobList` | items |
| `FailedJobResponse` | attempts, created_at, error_type, event_type, failed_at, id, task_id, workflow_id |
| `FlowsUpdateRequest` | flows, revision |
| `HTTPValidationError` | detail |
| `IntegrationResponse` | checks, created_at, error_code, finished_at, head_sha, id, purpose, stack_profile, status, workflow_id |
| `IntegrationStatus` | — |
| `InterventionResponse` | context, created_at, decision_record, expires_at, id, requested_action, requested_by, requested_by_agent_id, required_role, resolution, resolved_at, resolved_by_user_id, status, subject, task_id, type, workflow_id, workflow_prompt |
| `InterventionStatus` | — |
| `InterventionType` | — |
| `InvitationAcceptRequest` | token |
| `InvitationCreateRequest` | email, role |
| `InvitationCreatedResponse` | email, expires_at, id, invitation_token, role, workspace_id |
| `LivenessResponse` | status |
| `LoginRequest` | email, password |
| `MeResponse` | memberships, user |
| `MemberResponse` | email, joined_at, role, user_id |
| `MembershipResponse` | role, workspace_id, workspace_name |
| `MetricsResponse` | attempts, model_calls, range, tasks, tools, verification, workflows |
| `ModelCallGroup` | calls, failure_rate, key, label, latency |
| `ModelCallMetrics` | by_model, by_status, calls, failure_rate, latency |
| `ModelKeyCreate` | job, key, label, model, provider |
| `ModelKeyOrder` | ids |
| `ModelKeyResponse` | created_at, enabled, id, job, key_hint, label, last_error_code, last_used_at, model, position, provider, resting_until, test_error_code, test_status, tested_at |
| `ModelKeyUpdate` | enabled, job, key, label, model |
| `ModelKeysResponse` | jobs, keys, providers, storage_available |
| `ModelPriceResponse` | cached_input_price_per_million, input_price_per_million, is_mock, model, output_price_per_million |
| `ModelSettings` | credential_ref, max_output_tokens, profile, temperature |
| `NextStepResponse` | actor, assessed_at, graph_version, kind, summary, task_ids |
| `OverviewResponse` | agents, range, totals, workflows |
| `PackageLabel` | — |
| `PackageResponse` | archive_artifact_id, changes, created_at, error_code, excluded_count, file_count, head_sha, id, label, report_artifact_id, status, workflow_id |
| `PackageStatus` | — |
| `Page_AgentResponse_` | items, limit, offset, total |
| `Page_AgentVersionResponse_` | items, limit, offset, total |
| `Page_ApprovalDecisionResponse_` | items, limit, offset, total |
| `Page_FailedJobResponse_` | items, limit, offset, total |
| `Page_InterventionResponse_` | items, limit, offset, total |
| `Page_MemberResponse_` | items, limit, offset, total |
| `Page_ProposalResponse_` | items, limit, offset, total |
| `Page_TaskResponse_` | items, limit, offset, total |
| `Page_WorkflowResponse_` | items, limit, offset, total |
| `Page_WorkspaceResponse_` | items, limit, offset, total |
| `PauseReason` | — |
| `PlanBasisTask` | key, task_id, title |
| `PlanConfirmRequest` | acknowledge_warnings, existing_tasks, revision |
| `PlanDraftList` | items |
| `PlanDraftPreview` | basis, created_at, issues, kind, plan, prompt_version, stages, task_count, version |
| `PlanDraftSummary` | basis, created_at, kind, prompt_version, task_count, version |
| `PlanIssueResponse` | code, message, severity, task_keys |
| `PlanStatus` | — |
| `PreviewResponse` | created_at, error_code, expires_at, id, status, stopped_at, url |
| `PricingResponse` | currency, effective_from, loaded_at, providers, source, version |
| `ProgressResponse` | attention, completed_weight, explanation, integration, open_requests, package, percent, phase, remaining, tasks, total_weight |
| `ProposalCreateRequest` | category, configuration, description, name, rationale |
| `ProposalDecisionRequest` | note |
| `ProposalResponse` | agent_id, category, created_at, description, id, name, proposed_configuration, rationale, requested_by, review_note, reviewed_at, reviewed_by, source_task_id, source_workflow_id, status, workspace_id |
| `ProviderOption` | id, name |
| `ProviderPricing` | models, provider, reports_usage |
| `Range` | end, start |
| `Rate` | denominator, numerator, value |
| `ReadinessResponse` | checks, status |
| `RegisterRequest` | email, password, workspace_name |
| `RejectRequest` | note, then |
| `ReportAttempt` | agent_id, agent_name, agent_version, attempt_number, completed_at, duration_seconds, error_code, started_at, status, verification |
| `ReportDeliverable` | content, name, truncated |
| `ReportIntervention` | created_at, decided_role, decision, id, outcome, requested_action, requested_by, resolved_at, status, subject, task_id, then, type |
| `ReportMetrics` | attempts, attempts_by_status, elapsed_seconds, tasks, tasks_by_status, verifications_failed, verifications_passed |
| `ReportPause` | actor, at, pause_reason |
| `ReportRecovery` | escalations, expired_requests, failed_attempts, failed_background_jobs, pauses, reassignments, retries |
| `ReportTask` | assigned_agent_id, assigned_agent_name, assigned_agent_version, attempts, completed_at, deliverables, depends_on, id, priority, removed, required, required_skills, started_at, status, title |
| `ReportVerification` | issue_codes, outcome, verifier |
| `ReportWorkflow` | autonomy_policy, budget_limit, completed_at, confirmed_plan_version, created_at, currency, deadline, id, max_parallel_tasks, pause_reason, prompt, started_at, status |
| `RevisionReasonRequest` | reason, revision |
| `RevisionRequest` | revision |
| `SelectionFactor` | detail, name, outcome, points |
| `SessionResponse` | access_expires_at, memberships, session_expires_at, user |
| `StackQuality` | average_fix_rounds, passed_eventually, passed_first_time, projects, stack_profile |
| `TaskCounts` | completed, in_progress, needs_attention, total, waiting |
| `TaskCreateRequest` | acceptance_criteria, deliverables, depends_on, description, expected_output_schema, input_references, priority, required, required_skills, title |
| `TaskMetrics` | completed, first_attempt |
| `TaskResponse` | acceptance_criteria, assigned_agent_id, assigned_agent_version_id, attempt_count, completed_at, created_at, deliverables, depends_on, description, effort_points, expected_output_schema, file_scope, id, input_references, priority, removed, required, required_skills, revision, started_at, status, title, updated_at, workflow_id |
| `TaskStatus` | — |
| `TaskUpdateRequest` | acceptance_criteria, deliverables, description, expected_output_schema, input_references, priority, required, required_skills, revision, title |
| `TokenBreakdownResponse` | group_by, range, rows, time_zone, totals, truncated |
| `TokenRow` | cached_input_tokens, calls, input_tokens, key, label, output_tokens |
| `ToolGroup` | calls, denial_rate, duration, failure_rate, key, label |
| `ToolInvocationResponse` | created_at, duration_ms, error_code, id, input_hash, output_reference, status, tool_name |
| `ToolInvocationStatus` | — |
| `ToolMetrics` | by_status, by_tool, calls, denial_rate, duration, failure_rate |
| `ToolPermission` | access, tool |
| `UiFlow` | name, steps |
| `UiStep` | action, target, value |
| `UsageTotals` | cached_input_tokens, calls, costs, input_tokens, output_tokens, unpriced_calls |
| `UserResponse` | created_at, email, id |
| `ValidationError` | ctx, input, loc, msg, type |
| `VerificationCheck` | name, outcome |
| `VerificationIssue` | code, criterion_id, deliverable, location, severity |
| `VerificationList` | items |
| `VerificationMetrics` | deterministic_pass_rate, semantic_pass_rate |
| `VerificationOutcome` | — |
| `VerificationResponse` | checks, created_at, execution_id, findings, id, issues, outcome, task_id, verifier |
| `WorkflowAnalyticsResponse` | by_agent, by_model, by_task, totals, workflow_id |
| `WorkflowCostsResponse` | budget, cached_input_tokens, calls, calls_by_status, checked_calls, input_tokens, mismatched_calls, output_tokens, reconciled, totals, unpriced_calls |
| `WorkflowCreateRequest` | kind, prompt, settings |
| `WorkflowEventResponse` | created_at, event_type, id, payload, sequence, task_id |
| `WorkflowEventType` | — |
| `WorkflowKind` | — |
| `WorkflowMetrics` | by_status, duration, finished, in_flight |
| `WorkflowReport` | costs, final, generated_at, interventions, metrics, recovery, report_version, requirements, tasks, usage, workflow |
| `WorkflowResponse` | allow_dynamic_agent_proposals, analysis_status, autonomy_policy, autopilot_stop_reason, autopilot_user_id, base_head_sha, base_workflow_id, budget_limit, completed_at, confirmed_plan_version, created_at, created_by_user_id, currency, deadline, id, kind, max_parallel_tasks, next_step, normalized_requirements, pause_note, pause_reason, paused_at, paused_by_user_id, plan_status, project_spec, prompt, revision, started_at, status, updated_at, workspace_id |
| `WorkflowSettings` | allow_dynamic_agent_proposals, autonomy_policy, budget_limit, currency, deadline, max_parallel_tasks |
| `WorkflowStatus` | — |
| `WorkflowTransitionRequest` | reason, revision, to_status |
| `WorkspaceApplicationResponse` | commit_sha, created_at, error_code, execution_id, files_removed, files_written, id, status, task_id |
| `WorkspaceApplicationStatus` | — |
| `WorkspaceResponse` | created_at, id, name, owner_id, role |
| `WorkspaceRole` | — |
