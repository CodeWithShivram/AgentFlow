# Security Assessment — AgentFlow

*2026-11-29 · A design and code review of the controls in the repository, plus automated dependency scans run for this report. **This is not a formal security audit or penetration test.** None has been performed (planned as Step 8.5).*

## 1. Authentication
- **Passwords:** hashed with **Argon2id** (`argon2-cffi`).
- **Tokens:**
  - JWT access tokens and rotating refresh tokens, delivered **only as HttpOnly cookies** (access: SameSite=Lax; refresh: SameSite=Strict, sent only to `/api/v1/auth`), never in bodies or local storage;
  - signing keys have ids (rotation supported) and must be at least 32 characters;
  - refresh, CSRF and invitation tokens are stored **only as hashes**;
  - reusing a rotated refresh token **revokes the whole session** (tested).
- **Rate limits:** on register, login (by IP and by email), refresh and logout. The limiter **fails closed** if Redis is unavailable.
- **Production settings:** refuse placeholder secrets and insecure cookie or CORS settings.

## 2. Authorisation and RBAC
- **Roles:** VIEWER < MEMBER < ADMIN < OWNER per workspace. Each route declares its minimum role through `workspace_role(min)`.
- **Non-members get 404,** so a workspace's existence is not revealed.
- **Defence in depth:** PostgreSQL **row-level security** is enabled and forced on every workspace table. The API connects as a restricted role in the tenant group and sets `app.user_id` per transaction; the worker uses a platform role with explicit per-table grants. A test asserts that RLS covers exactly the workspace tables.
- **Stricter rules:** HIGH-risk agent actions need OWNER; approvals record the deciding role immutably.

## 3. Data protection
- **Model keys:** encrypted with AES-256-GCM under a master key from `.env`, bound to their workspace, row and provider. Never returned or logged; only a 4-character hint is shown.
- **Logs:** JSON with a redaction filter for configured secrets. Prompts, model outputs and agent text are never logged.
- **Errors:** responses never include exception text, stack traces or submitted values.
- **Packages:** generated packages are secret-scanned (private keys, cloud keys, provider keys, GitHub tokens, credentials in URLs). Any hit refuses the package; a denylist excludes `.env`, keys, databases, logs and VCS folders.
- **Not encrypted:** data in PostgreSQL other than model keys (prompts, plans, outputs) relies on host and database security.

## 4. Input validation
- **Requests:** strict Pydantic models (types, lengths, patterns; `extra="forbid"`).
- **Database:** check constraints for state rules; triggers for immutability and completion.
- **Plans:** schema and DAG validation (pure modules shared by the API and workers).
- **Model output:** treated as **untrusted**. Prompts carry user and agent content only inside delimiters, outputs are validated against Pydantic schemas, and model text is never used in error codes or logs.
- **File paths from agents:** checked against task scopes; links and path escapes are refused when applying and packaging.

## 5. Secrets management
- **Configuration:** only through `Settings` from `.env` (gitignored). `.env.example` has placeholders only.
- **Repository check:** no secrets are committed (see the scan in §11).
- **Not available:** a secrets manager or vault integration. The `credential_ref` field on agents is reserved and not implemented.

## 6. Dependency security (scanned 2026-11-29)

| Scope | Tool | Result |
|---|---|---|
| Backend production dependencies (117 pinned packages from `uv.lock`) | `pip-audit` (PyPI advisory database) | **No known vulnerabilities** (`../08_Testing_And_Quality/evidence/pip-audit.json`) |
| Frontend (`package-lock.json`) | `npm audit` | **7 moderate, 0 high, 0 critical**. All come from one advisory (`minimatch` ReDoS) in the ESLint / typescript-eslint **development** toolchain; none ships in the built app. A fix is available upstream (`evidence/npm-audit.json`) |

Neither scan runs automatically in CI (a recommendation below).

## 7. API security
- **Requests:** CSRF double-submit plus Origin allow-list on unsafe methods; a strict CORS allow-list; request ids on every response.
- **Concurrency:** idempotency keys for workflow creation; optimistic `revision` checks on edits.
- **Docs:** the OpenAPI docs are disabled in production.

## 8. Database security
- **Roles:** separate admin (migrations only), API and worker roles. Applications never connect as the owner.
- **Isolation:** RLS policies, plus composite foreign keys that prevent cross-workspace references.
- **Network:** PostgreSQL and Redis bound to 127.0.0.1 in the Compose file, with passwords.
- **Open item:** the schema owner is still the administrator (OD-20). A non-superuser owner is recommended before hosting.

## 9. Execution isolation (generated code)
- **Sandbox runs:** a fresh container per check from locally built, pinned images, with `--network none`, a read-only root, a tmpfs `/tmp`, `--cap-drop ALL`, `no-new-privileges`, a non-root user, PID, memory and CPU limits, timeouts, and `--pull never`. A throwaway copy of the project; environment variables are not passed through.
- **Live previews:** the app container sits on an `--internal` network (no internet, no host). Only a platform relay container publishes a port, on 127.0.0.1. Previews expire after 15 minutes; at most 3 per workspace.
- **Tested:** no network, a timeout kills and removes the container, and a preview cannot reach the internet or the host.

## 10. Logging and monitoring considerations
- **Logs:** structured JSON with request ids; secrets redacted. The outbox keeps an error *type* only for clients.
- **Not available:** centralised log shipping, alerting and audit-log export.

## 11. Repository secret scan (2026-11-29)
A pattern scan over the files that would be packaged (the same patterns as the packaging scanner, plus generic `api_key=`/`password=` assignments) found **no real secrets**. Hits were placeholders (`change-me`), test fixtures with obvious fake values, and the documented test master key. The real `.env` is gitignored and excluded from every ZIP. Details: `../FINAL_DELIVERY_VALIDATION.md`.

## 12. Threat model (lightweight, STRIDE-style)

**Assets:** user accounts and sessions; workspace data (prompts, plans, generated code, reports); model API keys (platform and workspace); the operator's host and network; model spend.

**Threat actors:** an external attacker on the network; a malicious or curious workspace member; a member of another workspace; adversarial content inside prompts or model output (prompt injection); malicious generated code.

**Attack surfaces:** the web UI and HTTP API; cookies and sessions; background job payloads; model prompts and outputs; generated code executed in the sandbox; live preview ports; the `.env` file and database.

| # | Threat | Surface | Mitigation | Residual risk |
|---|---|---|---|---|
| T1 | Credential stuffing / brute force | Login | Argon2id, rate limits by IP and email, fails closed | Low; no MFA |
| T2 | Session theft via XSS | Cookies | HttpOnly cookies, React escaping, model text rendered as plain text | Medium until a CSP with nonces is set (OD-19) |
| T3 | CSRF | Unsafe API calls | Double-submit token + Origin allow-list + SameSite=Lax | Low |
| T4 | Cross-tenant data access | API, DB | Role checks (404), RLS policies, composite FKs, tests | Low |
| T5 | Privilege escalation inside a workspace | Admin routes | Minimum role per route; OWNER for high-risk approvals | Low |
| T6 | Prompt injection makes an agent act outside its task | Model I/O | Delimited prompts, no tool use outside the contract (violations fail the attempt), platform-owned verification, human approvals for risky actions | Medium (inherent to LLMs); contained by the tool gateway and sandbox |
| T7 | Malicious generated code attacks the host or network | Sandbox | No network, read-only, non-root, no capabilities, limits; previews on an internal network | Medium: Docker isolation only; gVisor/rootless recommended before hosting |
| T8 | Secrets leak through packages or logs | ZIPs, logs | Secret scan refuses packages; denylist; log redaction; error handler | Low |
| T9 | Model key theft from the database | DB | AES-256-GCM with bound associated data; master key only in `.env` | Medium if the host (and `.env`) is compromised |
| T10 | Spend abuse | Model calls | Budgets, per-call usage records, bounded retries and fix rounds | Medium: no per-key spending limits yet |
| T11 | Spoofed client IPs behind a proxy | Rate limits | The direct peer IP is used | Open (OD-14) if deployed behind a proxy |
| T12 | Denial of service | API, workers | Rate limits on auth; parallel limits; sandbox timeouts | Medium: no load testing, no global quotas |

## 13. OWASP Top 10 (2021) mapping

| Category | Status |
|---|---|
| A01 Broken access control | Addressed: role checks + RLS, tested |
| A02 Cryptographic failures | Addressed: Argon2id, hashed tokens, AES-GCM for keys; TLS is the deployer's job (local runs use HTTP) |
| A03 Injection | Addressed: parameterised SQL (SQLAlchemy), no shell from user input (sandbox commands are fixed), prompt delimiting |
| A04 Insecure design | ADRs document threats per feature; verification and isolation by design |
| A05 Security misconfiguration | Production setting validation; docs disabled in production; CSP not yet set |
| A06 Vulnerable components | Scanned for this report (see §6); not automated in CI |
| A07 Identification and authentication failures | Rotation, reuse detection, rate limits; no MFA |
| A08 Software and data integrity failures | Locked dependencies, pinned sandbox base images, verified package checksums |
| A09 Logging and monitoring failures | Structured logs with redaction; no alerting |
| A10 SSRF | No catalog tool is implemented yet (including `web_search`), so agents cannot make network requests; generated code has no network. A future web tool needs SSRF controls |

## 14. Known security limitations and recommendations
1. **Before any hosted use:** resolve OD-14, OD-19 (CSP with nonces) and OD-20; run a security review and penetration test (Step 8.5).
2. **Dependency scanning:** add `pip-audit` and `npm audit --omit=dev` to CI; update the typescript-eslint toolchain to clear the moderate dev-only advisories.
3. **Sandbox:** consider gVisor or rootless Docker for stronger isolation.
4. **Accounts and keys:** add MFA, per-key spending limits and master-key rotation.
5. **Database:** encrypt backups; consider column encryption for sensitive prompts if required.
