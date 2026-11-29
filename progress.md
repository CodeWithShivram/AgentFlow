# AgentFlow Progress

## Current position
- Phase: 9 — Software project generation (ADR-0046; Phases 2–7 and Steps 8.1–8.2 complete; Phase 1 released as `v0.1.0`)
- Last completed step: 9.39 — Models per job and build quality (Phase 9 complete since 9.8)
- Next step: 8.4 — Safe workflow replay (then 8.5–8.7), or the Phase 9 follow-ups below; needs the owner's go-ahead

## Step 9.39 — models per job and a build-quality panel (ADR-0083, 2026-11-29)
- **Jobs:**
  - Requests carry planning, building, fixing or reviewing as their profile: planning and analysis are `planning`, semantic checks `reviewing`, agents `building`, and `fixing` in fix rounds.
  - Platform `MODEL_JOB_MODELS` picks the model (same provider as MODEL_NAME, validated).
  - Workspace keys get a "Used for" job (migration 0045): job keys first, then all-jobs keys; a job no key covers uses the platform key.
- **Build quality:**
  - `GET …/analytics/builds` returns first-time passes, eventual passes and average fix rounds per stack, from decided gate runs, with rates carrying numerator and denominator.
  - A card on the Projects page shows it.
- **Tests:**
  - Routing: unit tests for the platform model per job, settings validation, the store asked per job, plan requests as `planning`, and agent `building`/`fixing`/own profile.
  - Integration test: job keys first, then all-jobs keys, then the platform fallback.
  - Build quality: unit (rates, period, nulls) and API tests (re-checks and deleted projects ignored); frontend panel and model-keys tests.
- **Updated tests:** agents now send `building` instead of `default`, and two list tests find their request by URL (the page also loads the panel).
- **Checks:** backend gate **1496 passed, 2 skipped** (`-n 4`, 8.5 min); ruff, mypy and `alembic check` clean; frontend lint, typecheck, 226 tests and build passed.

## Step 9.38 — workspace model keys with ordered failover (ADR-0082, 2026-11-29)
- **Storage:** `model_credentials` (migration 0044, RLS), keys AES-256-GCM under `MODEL_KEYS_MASTER_KEY`.
  - The associated data binds each value to its workspace, row and provider.
  - New dependency: `cryptography` 50.0.2.
  - A master key was generated into the local `.env` (not printed, gitignored).
- **API:** `/workspaces/{id}/model-keys` (ADMIN): list, add, `PATCH` (label, model, enabled, replace key), `POST …/order`, test, delete. Delete is soft and wipes the ciphertext.
- **Gateway:**
  - `KeyStore`/`DatabaseKeyStore` give the workspace's enabled keys in order.
  - `KeyFailureError` codes (rate limited, out of credit, rejected, model not found) rest the key and fail over; overloads retry the same key first; malformed requests fail at once.
  - Usage rows get `credential_id` and the serving provider.
  - Fixed: the fallback model reused MODEL_API_KEY, and fallback calls recorded the main model's provider.
- **Worker:** `model_key.test` makes one tiny recorded call (`credential_test`, a platform purpose).
- **UI:** Settings → Model providers (order, enable, test, replace, delete; hints only).
- **Tests:**
  - `test_model_keys.py` (crypto binding, classification, rests, failover order, records, no failover for malformed requests, no platform fallback when keys exist, key tests).
  - `test_model_keys_api.py` (API and admin rules, never returning the key, worker test, rest-and-next through the database, usage `credential_id`).
  - Frontend `model-keys.test.tsx`.
  - Two tests updated for intended changes: a rate limit is now recorded as `KEY_RATE_LIMITED`, and `credential_test` is a platform purpose.
  - PyJWT's types changed with `cryptography` installed; one deliberate `alg=none` test got a type ignore.
- **Checks:** backend gate **1487 passed, 2 skipped** (`-n 4`, 8.5 min); ruff, mypy and `alembic check` clean; frontend lint, typecheck, 223 tests and build passed.

## Step 9.37 — joint fixes and why a project needs a person (ADR-0081, 2026-11-29)
- **Joint fixes:** when a failure names files of both the tests' owner and a code owner, one fix task owns both scopes. It is led by the UI owner, else a non-setup code owner. Unattributed failures keep one fix per owner.
- **Attention:** `app/services/attention.py` turns stored state into fixed reasons, including STALLED (running, or planning with a job pending, with nothing in flight and no event for 15 min).
  - Exposed by `GET …/workflows/attention` and the progress `attention` field.
  - The project list shows badges; the project page lists each reason with where to act.
- **Dropped: merging checks into one container.** Measured React runs take about 11 s for all four checks.
- **Found:** the 6 idle projects from Nov 26–27. Four wait for a person (3 planning failed, 1 plan to confirm); two have a ready task with no agent. They are now labelled.
- **Tests:** `test_fix_groups.py` (3), a joint-fix integration test, `test_attention.py` (unit 14, API 1), and frontend list/page tests.
- **Checks:** backend gate **1464 passed, 2 skipped** (the machine was under heavy load: 68 min); frontend lint, 220 tests and build passed.

## Step 9.36 — planned flows as the shared specification (ADR-0080, 2026-11-29)
- **Evidence:** the live tip calculator completed only after 10 integration runs and a resume.
  - The flows, the page (UI task) and the tests (tests task) each read "tip and total" differently: whole bill or per person.
  - Fixes bounced between the tasks; some tests matched several elements.
- **Change:**
  - Planner `software_plan/v13`: flows are the shared spec; a computed value gets one exact example in both tasks' acceptance criteria; expected texts never contain each other.
  - The contract's `ui_flows_rule`: render each expected text in one element; tests use the flows' inputs and texts, each matching one element.
- **Tests:** `test_plan_generation.py` and `test_specialists.py` assert the new rules. Backend gate: **1446 passed, 2 skipped** (`-n 4`).

## Follow-up — clearer flow failures for React projects (2026-11-29)
- **Live run:** the tip-calculator prompt blocked after 2 fix rounds.
  - The planned flow expected whole-bill amounts (`Tip Amount: $15.00`); the app showed per-person amounts (`$7.50`).
  - The check only said "did not appear", so the fixes never changed the numbers.
  - Run 1 also hit TypeScript 7's side-effect import check on `./styles.css` (the project had no `vite-env.d.ts`).
- **Fixes:**
  - `ui_smoke.py` now adds what the page shows near a missing expected text ("; the page shows 'Tip Amount: $7.50'").
  - The React starter `tsconfig.json` loads `vite/client` types, so CSS imports always type-check.
  - Both images were rebuilt.
- **Checks:** `test_react_profile.py` and `test_web_ui_checks.py` (15 passed, real Docker; 2 new tests); `quick.ps1 -Tests` (972 passed). On the real tip-calculator files, the message now names `'Tip Amount: $7.50'`.

## Steps 9.34 and 9.35 — live preview and React websites (ADR-0078, ADR-0079, 2026-11-29)
- **One commit for both:** they share the preview runner, the project page and the profile set, so the changes could not be split cleanly.
- **9.34 Live preview:**
  - `app/sandbox/preview.py`: the app runs on an `--internal` Docker network (no internet, no host) with sandbox hardening. A gateway container runs only the platform's TCP relay and publishes one 127.0.0.1 port. Names come from the preview id.
  - Migration 0043: `project_previews` (RLS; worker SELECT and UPDATE).
  - Outbox events `project.preview_start`/`stop`; `preview_job` (claim → start → finish).
  - Beat `stop_expired_previews` (every 60 s, 15-minute expiry).
  - Routes `GET`/`POST`/`DELETE …/preview` (VIEWER reads; MEMBER acts; at most 3 active per workspace).
  - The leftover sweep now covers `agentflow-prv-*` containers, networks and folders.
  - UI: a **Live preview** card (start, open, stop, time left, failure reasons).
- **9.35 React websites:**
  - Profile `node-24-react` (Vite 8.4, React 19.3, TypeScript 7.0, Vitest 5.1, jsdom, Testing Library), with 10 starter files.
  - Image `node-24-react:1`: built on the local `python-3.12-web:1` image (for Playwright and Chromium), Node 24, and `npm ci --ignore-scripts` from the committed lockfile.
  - Checks: typecheck, tests, build and `ui`. `ui_smoke.py` gained `--dist/--html/--page`, so it serves a built site and names `index.html`/`src/App.tsx`.
  - Planner `software_plan/v12` says when to choose React; React previews build the site and serve it; the run guide is npm-based.
  - Browser profiles are now detected by `preview`, both in the backend and in the frontend's `BROWSER_PROFILES`.
- **Test fix:** test role provisioning retries on PostgreSQL deadlocks. Two xdist workers granting the shared group roles at once deadlocked, erroring every test in one worker.
- **Tests:**
  - `test_previews.py` (API, jobs, expiry, limits) and `test_preview.py` (unit).
  - Real Docker: `test_preview_sandbox.py` (page served; internet and host blocked; clean stop) and `test_react_profile.py` (the starter passes all four checks with a flow and screenshots; a type error fails; the React preview serves the build).
  - Sweep, run-guide and profile tests; frontend `live-preview.test.tsx`.
- **Parallel-safety fixes:** the relay's idle-transaction check counts only its own database, and the sandbox timeout test looks for its own container name. Other workers' sessions and containers had made both fail under `-n 4`.
- **Checks:**
  - Backend gate: **1444 passed, 2 skipped** (`-n 4`, 10.5 min).
  - ruff, mypy and `alembic check` clean.
  - Frontend: lint, typecheck, `npm test` (218 passed) and build passed.
  - The images `python-3.12-web:1` and `node-24-react:1` were rebuilt locally.
- **Environment note:** Docker Desktop stopped during the first gate run (the database became unreachable). It was restarted, and the gate was re-run.

## Step 9.33 — server-side Build it for me (ADR-0077, 2026-11-28)
- **Why:** the client-side autopilot (ADR-0063) stopped when the tab closed.
- **Design:** a loop in the **API process**, acting as the person who started it: their row-level security, membership, role and audit. A worker version would have needed sync copies of the plan services and much wider worker privileges.
- **What:**
  - Migration 0042: `autopilot_user_id`, `autopilot_stop_reason`, events `AUTOPILOT_STARTED`/`AUTOPILOT_STOPPED`, and `public.autopilot_work(limit)` (SECURITY DEFINER, tenant group only; only projects whose person is still a member).
  - Routes `POST`/`DELETE …/autopilot`.
  - `app/services/autopilot.py`: pure `next_step`, `advance` (one step per tick through `user_transition`, `preview_plan_draft`, `confirm_plan_draft`), `tick`, `run_forever`. The lifespan task runs every `AUTOPILOT_POLL_SECONDS` (default 3; 0 in tests).
  - An admin's autopilot approves; a member's waits for approval, then continues. It stops for failed planning, questions, plan errors and step errors; revision conflicts are retried.
  - The frontend button starts it on the server; the page says "Building automatically. You can close this page." with **Stop**, and explains stop reasons.
  - CI runs pytest with `-n 4`.
- **Tests:** `test_autopilot.py` (an admin's project PENDING → RUNNING through the real API, jobs and `tick`; a member's waits until an admin approves, then starts; availability and roles; stop); `test_autopilot_steps.py` (13 step rules); frontend start, stop and stop-reason tests (Strict Mode).
- **Checks:**
  - Backend gate: **1429 passed, 2 skipped** (`-n 4`, 9 min under load).
  - Frontend: lint, typecheck, `npm test`, and `npm run build` passed.

## Step 9.32 — parallel test runs (ADR-0076, 2026-11-28)
- **pytest-xdist** (new dev dependency) with 4 workers in `scripts/check.ps1`.
- **Per-process isolation:** random-suffixed test roles; Redis database 15 − worker index (never 0 or 1); fixed parametrized UUIDs in two tests (xdist refused differing test IDs); the sandbox clean-up test uses its own temp folder.
- **Found on the way:**
  - The readiness tests shared Redis database 0 with the running dev stack, whose relay rewrote the heartbeat key; serial runs passed by timing only.
  - xdist `--dist loadgroup` did not group tests under pytest 9.2, so per-process Redis databases replace grouping.
- **Measured:** full suite 4 min 07 s alone (2 isolation failures, then fixed); full gate **1413 passed, 2 skipped in 6 min 32 s** with the dev stack running (10–15 min before).

## Steps 9.28–9.31 — search, duplicate, notifications, flow screenshots, leftover sweep (2026-11-28)
- **9.28 (ADR-0073):**
  - The workflow list takes `q` (prompt or project name, case-insensitive, `%`, `_` and `\` literal, max 200 characters).
  - The Projects list has a debounced search box and a status selector, both in the URL; any change returns to page 1; "No matching projects" when filtered.
  - **Duplicate** opens New project with `?from=<id>` and pre-fills the prompt.
- **9.29 (ADR-0073):** **Notify me when it's done** asks permission. The page notifies once when a background project page's phase becomes COMPLETED, FAILED or NEEDS_ATTENTION (Notification API only).
- **9.30 (ADR-0074):** `ui_smoke.py` saves `.agentflow/flow-<n>.png` after each flow. The integration job stores them as UI_PREVIEW artifacts and links `flow_preview_artifact_ids`; the project page shows a captioned strip. Bug found while building: the step loop reused `number`, so a three-step flow saved `flow-3.png`; fixed, and a sandbox test checks the stored name.
- **9.31 (ADR-0075):** `sweep_leftovers` in the hourly cleanup removes `agentflow-sbx-` containers and `agentflow-sbx-*`/`agentflow-pkg-*` temp folders older than 2 h, nothing else; without Docker it sweeps only folders.
- **Tests:**
  - Backend: search, including literal `%`/`_` and the length limit; flow screenshots stored and linked (sandbox); sweep unit tests (old vs new, foreign names, Docker down).
  - Frontend: list filters from and to the URL; duplicate pre-fill; notifications (background only, once, permission); the flow strip.
- **Checks:**
  - Backend gate alone: **1413 passed, 2 skipped** (10 min).
  - Frontend: lint, typecheck, `npm test` **225/225**, and `npm run build` passed.
- **Not done:** real Gemini prices. The rules forbid inventing or fetching prices, so they need the owner's numbers.

## Step 9.27 — starters for data apps and command-line tools (ADR-0072, 2026-11-28)
- **Why:** the second smoke run's first gate failed on `sqlite3.OperationalError: no such table`. Generated tests used `TestClient(app)` without `with`, so the app's startup never created the tables.
- **What:**
  - Web starter `main.py` has a FastAPI `lifespan` that creates the tables, then sample data. A new `tests/test_api.py` starter opens `with TestClient(app) as client:`. The conventions and `software_plan/v11` say the same.
  - The `python-3.12` profile gets starters `src/<package>/__main__.py` (`main(argv) -> int`) and `tests/test_cli.py`.
  - `starters_for` now fills in the package in content as well as in paths when the scope shows it.
- **Tests:** starter selection and content (web tests open the client; CLI entry point compiles); a sandbox test where a project made only of the web starters passes all four checks.
- **Checks:** backend gate alone: **1410 passed, 2 skipped** (11 min 30 s).

## First live smoke test; click reaches checkboxes (ADR-0062 amendment, 2026-11-28)
- **`scripts/live-smoke.ps1` on Gemini (todo-lite):** COMPLETED and VERIFIED in 3.0 minutes. 4 tasks; 2 planned flows, both run by the last gate; 18 model calls, 68.6k input and 20.1k output tokens.
- **But: first gate FAILED and 2 fix rounds.** One real test bug (fixed in round 1). Then `UI flow 'View and Complete Task' step 2 (click 'Checkbox'): no visible button or link named 'Checkbox'`: the check could not click a checkbox at all.
- **Fix:** `click` also finds checkboxes, radio buttons, tabs and menu items by name or label; the planner is asked to name the specific item (`software_plan/v10`); a sandbox test ticks a checkbox by its label. The image was rebuilt.
- **Checks:** backend gate alone: **1406 passed, 2 skipped** (8 min 45 s).

## Steps 9.23–9.26 — re-checks, version changes, flow editing, live smoke test (2026-11-28)
- **9.23 re-checks (ADR-0068):**
  - `project_integrations.purpose` (`gate`, `recheck`; migration 0039; the update guard freezes it). Every gate reader ignores re-checks: `latest_integration`, the engine's completion rule, progress, and the change base.
  - `POST …/integrations/recheck` (MEMBER, COMPLETED only) writes `project.recheck`. `claim_recheck` (completed, not deleted, no running run) reuses `execute` and `finish`, which change status only for RUNNING workflows.
  - UI: **Re-run checks**, a "Re-check" badge and "Re-check passed: …".
- **9.24 version changes (ADR-0069):** `ProjectWorkspaces.changes_since_seed` (git diff from the seed commit) is stored in `project_packages.changes` (migration 0040) and shown in the build report ("Changes from the previous version") and in Deliverables (expandable).
- **9.25 flow editing (ADR-0070):** `PATCH …/ui-flows` (MEMBER, revision; web projects; PLANNING, AWAITING_APPROVAL, READY, PAUSED or BLOCKED; `FLOWS_NOT_EDITABLE` otherwise; event `PROJECT_FLOWS_UPDATED`, migration 0041). The **Edit flows** editor is on the project page.
- **9.26 live smoke test (ADR-0071):** `scripts/live-smoke.ps1` and `scripts/live_smoke.py`.
- **Tests:**
  - Backend: `test_integration_recheck.py` (a failing re-check changes nothing; one at a time; the API); `changes_since_seed` unit test; the change project's package lists its changes through the API; the report section; `test_flow_editing.py`.
  - Frontend: re-check button and summary; `PackageChanges`; `flow-editor.test.tsx` (cleaning; editing a blocked project's flow saves with the revision; read-only while running).
- **Checks:**
  - Backend gate alone: **1406 passed, 2 skipped** (15 min 48 s). The 9.23 and 9.24 code was also covered by a separate gate (1403 passed).
  - Frontend: lint, typecheck, `npm test` **219/219**, and `npm run build` passed.
- **Commits:** 9.23–9.25 are one commit, because they touch the same files (workflow service, project page, API types) and partial staging is unavailable here; 9.26 is separate.

## Steps 9.21 and 9.22 — project page clarity and a run guide (ADR-0067, 2026-11-28)
- **9.21 project page:**
  - A **Planned user flows** card (steps in words: Click "…", Fill "…" with "…", See "…").
  - Passed runs say **"Verified: 4 checks passed · 2 user flows"**: the browser check now stores its flow count (`ui_flows`).
  - A **Versions** card: the previous version (with commit) and the newer change projects built from this one, via the new `base_workflow_id` filter on the workflow list. It replaces the header link.
- **9.22 run guide:** the build report has a **Run it** section from the packaged files: web `PYTHONPATH=src uvicorn <pkg>.main:app --port 8001` (plus PowerShell and the URL), CLIs `python -m <pkg> --help`, else the README. Web READMEs are asked to use port 8001 (`software_plan/v9`).
- **Tests:** `tests/unit/test_run_guide.py`; the list filter in `test_change_projects.py`; the flow count and Run it section in the web package test; `project-extras.test.tsx` (summary, flows, versions); the project page test updated for the Versions card.
- **Checks:**
  - Backend gate alone: **1398 passed, 2 skipped** (14 min 28 s).
  - Frontend: lint, typecheck, `npm test` **214/214**, and `npm run build` passed.

## Step 9.20 — model retry and fallback (ADR-0066, 2026-11-28)
- **Why:** Gemini's frequent 503 "high demand" forced the lite model. Agent attempts and evaluations failed on a single transient error.
- **What:**
  - `LiteLLMAdapter` raises `TransientModelError` for `ServiceUnavailableError`, `RateLimitError`, `InternalServerError`, `Timeout` and `APIConnectionError`.
  - `ModelGateway.complete` retries the model `MODEL_TRANSIENT_RETRIES` times (default 1, 2 s backoff), then tries `MODEL_FALLBACK_NAME` (optional, no wait before switching).
  - Every attempt is its own usage row with the model actually used; transient failures are recorded as `MODEL_UNAVAILABLE`. Other errors are not retried; LiteLLM's own retries stay off.
- **Tests:** gateway: retry then success; fallback after retries; all busy fails with every attempt recorded; other failures not retried. Adapter: a real LiteLLM `ServiceUnavailableError` twice, then the fallback answers; `BadRequestError` is one call. The old one-failed-call test now runs with retries 0 and expects `MODEL_UNAVAILABLE`.
- **Checks:** covered by the 1395-test gate above; unit tests 943/943.

## Step 9.19 — quick checks and a sandbox marker (ADR-0065, 2026-11-28)
- **`scripts/quick.ps1 [-Tests]`:** checks what changed since HEAD. Backend: ruff format and check on the changed files, then mypy. Frontend: eslint on the changed files, the typecheck, and `vitest related`. `-Tests` adds the backend unit tests (about 40 s). Ran green on the working tree.
- **`sandbox` pytest marker** on the 23 tests that start Docker containers; `check.ps1 -NoSandbox` skips them on a machine without Docker.
- **The planned fast tier was measured and dropped:** alone it took 12 min 22 s against 12 min 09 s for the full suite. After the cheaper Docker probe, the sandbox tests take about 1.5 minutes; the time is in the database tests. The real speed-up is parallel test databases (later).
- **Process lesson:** a fast-tier timing run took 47 minutes and failed one test because I ran other pytest sessions at the same time (they share the test database roles). Never run two at once; this is now in CLAUDE.md.
- **Checks:** full backend gate alone: **1395 passed, 2 skipped** (12 min 09 s, covering Steps 9.19 and 9.20).

## Integration test flakiness: Docker probe and Git diagnostics (ADR-0050 amendment, 2026-11-28)
- **`DOCKER_UNAVAILABLE` and slow sandbox tests:** `docker info` (the probe before every sandbox run) takes about **7 s idle** on this machine, because it starts every Docker CLI plugin; `docker version` takes about 1.5 s. Under load the probe passed its 30 s timeout, so checks were reported not run. The probe is now `docker version`, still run before every run (fail-closed is unchanged).
  - `test_web_ui_checks.py`: 287 s → 81 s.
  - Full gate: **1390 passed, 2 skipped in 9 min 42 s** (13–19 min before).
- **`GIT_FAILED` apply under load (twice, full suite only):** not reproducible (16 projects × 15 rounds of parallel applies, also next to 12 CPU-heavy containers: 0 failures). So, no speculative retry; instead, Git failures now log subcommand, exit code and Git's own message, the apply log has the error code, and the test helper returns `failed:<code>`, so an unexpected failure explains itself.
- **Tests:** a unit test for the Git failure log. The affected suites pass (workspace, sandbox, project integration).

## Fix: "Build it for me" did nothing (2026-11-28)
- **Owner's report:** clicking Build it for me on a new kanban project did nothing; the API log shows no write request after the project was created.
- **Cause:** the component's "page still open" flag started true and was only cleared on unmount. React's development Strict Mode (`next dev`) mounts, unmounts and mounts again, so the flag stayed false and the loop ended before its first step, silently. The unit tests did not render in Strict Mode.
- **Fix:** the flag is set on every mount. The API-sequence test now renders inside `<StrictMode>`; it failed before the fix and passes after.
- **Checks:** frontend lint, typecheck and `npm test` 211/211.

## Re-verifying recipe-box on the current code; browser check fix (ADR-0062 amendment, 2026-11-28)
- **Change request on the stack restarted with `dev.ps1`** (one worker, current code): "show Ingredients and Instructions in the detail view; a labelled Category field".
  - Gemini changed only `static/` and `tests/test_api.py`. The gate now **refused** the project (no false VERIFIED). After two fix rounds the same two steps still failed, and the project was BLOCKED.
  - **Cause: the check, not the page.** `expect_text 'Ingredients'` waited for the first match, a hidden form label. `fill 'Category'` took the first labelled field, the page's filter dropdown, not the dialog's field, and `fill` cannot set dropdowns.
- **Fix** (`ui_smoke.py`; the image was rebuilt):
  - visible matches only, preferring an open dialog's;
  - dropdowns chosen by option text or value;
  - a missing option is named: "the dropdown labelled 'Category' has no option 'Snack' (options: Breakfast, Lunch, Dinner, Dessert)".
  - A sandbox regression test covers the hidden duplicate text, the duplicate labels and both dropdown cases.
- **Resumed the blocked project:** the first gate failed only on the real problem (no "Snack" option, clearly named). One fix round added it, and the second gate **passed all four checks with "2 planned user flow(s) passed"**. **COMPLETED and VERIFIED.**
- **Checks:**
  - `test_web_ui_checks.py` 9/9.
  - Backend gate: format, lint, mypy and alembic clean; `uv run pytest` 1388 passed, 2 skipped, 1 failed. `test_the_mock_project_passes_its_real_sandbox_checks` failed once on a workspace apply (Git) under load; it passed alone, and `test_project_integration.py` with `test_project_workspace.py` passed 3/3 in a row. This change touches no backend app code (only the check script, a test and docs).

## Step 9.18 — one-command local stack (ADR-0064, 2026-11-28)
- **Why:** five processes started by hand; Docker stopping overnight went unnoticed; AgentFlow's API on 8000 clashed with generated apps; and in Step 9.16 an older worker started separately took some of the jobs.
- **What:** `scripts/dev.ps1 up|down|restart|status|logs [-ApiPort 8010] [-WebPort 3000]`.
  - **up:** starts Docker Desktop if needed, then infra, migrations, roles, agents and prices (idempotent), then the API on **8010**, worker, Beat and `next dev` with `NEXT_PUBLIC_API_BASE_URL`. Pids and logs go to `.agentflow-dev/` (gitignored). It waits for readiness.
  - **up refuses** busy ports and any other AgentFlow process of this repository (API, worker, Beat, web).
  - **down** stops all of them and infra; data is kept.
- **Checks:**
  - `status` ran and listed Docker, the processes, 14 AgentFlow processes started at 15:53 outside the script, readiness and sandbox images.
  - `up` refused with the list of those processes.
  - **Not yet exercised at first:** the full `up` and `down` cycle, because it would stop the owner's running AgentFlow instance (started at 15:53).
- **Follow-up (owner approved the restart), with three fixes found by exercising it:**
  1. **`down` aborted:** stopping a parent's tree had already ended a listed child, and the native `taskkill` error is terminating under `$ErrorActionPreference = 'Stop'` in Windows PowerShell 5.1. Stopping now goes through `cmd /c taskkill ... >nul 2>&1` (`Stop-Tree`).
  2. **`up` never returned to a caller capturing its output:** `Start-Process -Redirect*` makes children inherit the caller's pipe. A WMI `Win32_Process.Create` attempt avoided that, but its processes were interrupted (`^C`) seconds after starting. The script now uses `Start-Process` without redirection (ShellExecute, no inherited handles), with `cmd /d /c "... > log 2> err"`.
  3. **`status` listed the script's own descendants** (cmd → uv → python) as other processes; it now excludes the whole tree.
  - **Verified:** `restart` stopped the owner's 15:53 instance (14 processes); `down` stopped everything and infra (ports free); `up` returned in 55 s with API ready (HTTP 200), worker, Beat and web (HTTP 200) running, and a clean `status` minutes later.

## Step 9.17 — Build it for me (ADR-0063, 2026-11-28)
- **Why:** starting a project took five manual steps on Plan & controls, and every live run used a script for them.
- **What:** **Build it for me** on the project page (members, while PENDING, PLANNING, AWAITING_APPROVAL or READY). After a confirmation, a client-side loop with the person's own session and the existing endpoints:
  1. PENDING → PLANNING;
  2. wait (3 s polls);
  3. confirm the latest draft, accepting warnings (errors stop);
  4. PLANNING → AWAITING_APPROVAL;
  5. → READY for admins only (members stop at "Waiting for an admin");
  6. start.

  It stops for failed planning and for the planner's questions. The step choice is the pure `nextAutopilotStep`. There is no backend change.
- **Tests:** `build-for-me.test.tsx`: every state × role; the full API sequence with revisions as an admin; it stops at plan errors without writing.
- **Checks:** frontend lint, typecheck, `npm test` **211/211** and `npm run build` passed.

## Step 9.16 — browser flow checks (ADR-0062, 2026-11-28)
- **Why:** the `ui` check only proved the first page loads. Features behind clicks, such as checkout in the change run, were never exercised.
- **What:**
  - **Plan:** web plans carry `project.ui_flows` (≤3 flows × 10 steps: `click` by visible name, `fill` by label with a value, `expect_text`), with prompts `software_plan/v8` and `software_change/v3`. Change plans see the current flows in `<current_project>`; the mock web plan has `MOCK_UI_FLOWS`.
  - **Contract v7** gives tasks the `ui_flows` with a fixed `ui_flows_rule`.
  - **Sandbox:** `DockerSandbox.run(inputs=)` writes platform files into the copy's `.agentflow/` folder after emptying it (projects cannot plant flows or a fake screenshot). The integration job passes `.agentflow/ui-flows.json` to the preview check, and `ui_smoke.py` runs each flow on a fresh page after the first-page screenshot, naming the failing step against `static/index.html`. The web image was rebuilt.
- **Tests:**
  - Unit: flow schema rules; flows only on web profiles; fill needs a value and only fill has one; the mock web flow; the prompt carries the flows.
  - Sandbox: the mock flow passes in Chromium; a missing Checkout button fails with the exact step message; a project's own `.agentflow/` files are replaced; the integration run reports "1 planned user flow(s) passed".
  - Contract version assertions updated to 7.
- **Checks:** backend gate. Format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1388 passed, 2 skipped** (13 min). An earlier gate start was stopped because mypy found 3 test-typing errors, now fixed.
- **Live run on Gemini** (recipe-box; backend on port 8010):
  - The plan had 2 flows (browse, search, open a recipe, expect "Ingredients"; add a recipe through labelled fields).
  - **Starter files worked:** the first gate's `web` check passed (no doctype or mount problems).
  - **Flows worked:** the first gate failed on 2 real UI gaps (no "Ingredients" in the detail view, no field labelled "Category") and on a broken test file. Fix tasks were created.
  - **The second gate was taken by another Celery worker:** one started at 15:53 outside this session (not by this session's script), still on the pre-9.16 code, sharing the broker. It ran no flows (it reported 0) and passed.
  - Re-running the `ui` check with the flows on the final code still fails both, so that project's VERIFIED package is **not** flow-verified. Lesson: never run workers on different code versions against one broker; Step 9.18's dev script refuses to start next to other AgentFlow processes.

## Step 9.15 — starter files for new web code (ADR-0061, 2026-11-28)
- **Why:** in 3 of 4 live web runs, the first gate failed on structure (no doctype, lang or title; GET / 404 because static files were not mounted), which cost a fix round each time.
- **What:**
  - `StackProfile.starter_files`; the web profile has `static/index.html` (doctype, lang, charset, viewport, title, stylesheet, deferred script) and `src/<package>/main.py` (FastAPI, `/api/health`, then the static mount last from `Path(__file__).parents[2] / "static"`).
  - `app/projects/starters.starters_for` (pure) picks the starters a scope covers, filling in the package from a `src/<pkg>/` scope entry.
  - The runner puts them in contract **v6** `starter_files` for new-code tasks only (not fix or change tasks), with a fixed `starter_rule` in the prompt.
- **Tests:** `tests/unit/test_starters.py` (scope selection; starters have the structure the checks need) and a specialist prompt test. Contract version assertions updated to 6.
- **Checks:** backend gate. Format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1383 passed, 2 skipped** (14 min). The live effect is measured with Step 9.16's run.

## Step 9.14 — sample data in generated apps (ADR-0060, 2026-11-28)
- **Owner's report:** their shop app showed no data. Its products table started empty, and the suggested fix was a startup step seeding about 6 products while the table is empty.
- **Planner rule** (`software_plan/v7`; changes `software_change/v2`): apps that store or list data ship with 6 to 10 realistic sample records, created at startup only while the store is empty, with an acceptance criterion on the data-store task.
- **Web `ui` check:** it records the page's `GET /api/...` JSON data responses on first load and fails when every one is empty (`[]`, or objects whose lists are all empty). The message names `src/<package>/main.py` and asks for startup sample records, so integration rework adds them. The image was rebuilt; there are no new dependencies.
- **Tests:** sandbox tests (empty store fails with the hint; seeded products plus an empty cart pass) and a planner unit test.
- **Live run on Gemini:** a "bookshelf" store on SQLite.
  - `database.py` counts the books and inserts 7 sample books only when the table is empty (written from the start because of the planner rule).
  - The first gate failed only on the usual doctype and static mount; one fix round later every check passed (compile, tests, web, ui including the data check). **COMPLETED and VERIFIED** in about 3 minutes.
  - The screenshot shows the 7 books in the grid with search and Add New Book.
- **Checks:**
  - Backend gate: format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1372 passed, 2 skipped** (10 min).
  - An earlier `test_web_ui_checks.py` run took 17 minutes while the machine was loaded after the Docker restart. Re-run alone it took 6 minutes, then 37 s for the slowest test; it was not a regression.

## Step 9.13 — delete any workflow (ADR-0058 amendment, 2026-11-28)
- **Owner's request:** make workflows deletable too, not just projects.
- **What changed:** the delete button moved to the shared `DeleteWorkflowAction` (`features/workflows/delete-workflow.tsx`). Admins now see **Delete workflow** (or **Cancel & delete**) on every workflow page, next to the workflow actions; afterwards the page returns to Workflows. The project page uses the same component. The API was already generic.
- **Tests:** `delete-workflow.test.tsx` (deleting with confirmation and revision, then back to Workflows; Cancel & delete while running) plus the existing project page test.
- **Checks:** frontend lint, typecheck, `npm test` **198/198** and `npm run build` passed. No backend change.

## Step 9.12 — change projects (ADR-0059, 2026-11-28)
- **Chosen as the most valuable next feature** (the owner said "go with the best feature you think"): follow-up changes to a completed project.
- **Backend:**
  - `POST …/workflows/{id}/changes` (MEMBER, idempotent) creates a PENDING project linked to a COMPLETED base whose latest integration PASSED (`base_workflow_id`, `base_head_sha`, migration 0038). It copies the base's settings and spec; the base is never modified.
  - `app/projects/changes.py` seeds the new workspace from the base's files at that commit (plan job, and the apply job if needed; idempotent), refusing `BASE_CHANGED`, `BASE_UNAVAILABLE` and `BASE_TOO_LARGE`. It also builds the planner's `<current_project>` (every path, plus contents up to 60 files and 60k characters).
  - Prompt `software_change/v1`; mock `mock_software_change`. Change plans need no owners for shared files (plan job and confirmation).
  - Every change task gets `current_files`, the rest of the project as `dependency_files`, and a fixed `change_rule`.
- **UI:** a "Request a change" card on completed projects (members). Change projects show "Changes the previous project at commit …" with a link to it.
- **Tests:** `tests/integration/test_change_projects.py` (who can change what, idempotency, deleted base; seeding, planner context and profile, draft scopes, confirmation without shared owners, change-task context, base untouched; a moved base fails with BASE_CHANGED); a specialist unit test (change_rule and the mock keeps scope files); 2 frontend tests.
- **Checks:**
  - Backend gate: format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1369 passed, 2 skipped** (21 min).
  - Frontend: lint, typecheck and `npm test` 196/196 passed.
- **Live run on Gemini:** a change to yesterday's verified mini-shop: "Add a checkout … POST /api/checkout … confirmation with the order number … tests".
  - The plan had 3 tasks with exact file scopes: `store.py` and `main.py`; `index.html`, `styles.css` and `app.js`; `tests/test_api.py`.
  - All were built and verified, and the **first integration passed** compile, tests (13 mentions of checkout), web and ui. **COMPLETED with a VERIFIED package** in about 2.7 minutes.
  - Compared with the base ZIP: 6 files changed; `README.md`, `pyproject.toml`, `__init__.py` and `models.py` are byte-identical. The base project is unchanged.
  - The screenshot shows the empty-cart start page: the new Checkout button and dialog only appear with items, and the UI check does not click through flows (a known limit).
- **Environment:** the web dev server had stopped with Docker overnight; it was restarted with the API, worker and beat.

## Step 9.11 — delete projects (ADR-0058, 2026-11-28)
- **Owner's request:** an option to delete projects.
- **Soft delete:** a hard delete would break append-only history and spend analytics.
  - `DELETE …/workflows/{id}?revision=N` (ADMIN) works only on idle workflows (PENDING, COMPLETED, FAILED, CANCELLED); anything else gets 409 `WORKFLOW_ACTIVE`, and the check constraint `deleted_only_when_idle` enforces the same rule.
  - It sets `deleted_at` and `deleted_by_user_id` (migration 0037), records `WORKFLOW_DELETED` and writes `workflow.purge`.
  - The workflow repository hides deleted rows, so every workflow route returns 404 for them; the interventions inbox hides their requests. Usage analytics and the approval audit keep their records.
- **Purge job** (`app/projects/purge_job.py`, idempotent): marks AVAILABLE artifacts DELETED, then removes their bytes and the Git workspace (`ProjectWorkspaces.remove`, which refuses links). The package job ignores deleted workflows.
- **UI:** admins get **Delete project** on the project page, or **Cancel & delete** while the project is active (a cancel transition, then the delete, behind one confirmation). Afterwards the page returns to Projects.
- **Checks:** a full backend gate. Format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1365 passed, 2 skipped** (18 min). Frontend: lint, typecheck and `npm test` 194/194 passed.
- **Environment:** Docker Desktop had stopped overnight (database connection timeouts). It was restarted with `scripts/infra.ps1 up`; volumes and images were intact.

## Live run: mini-shop website on Gemini (2026-11-27)
- **Run 1:** Gemini chose `python-3.12-web` and gave `static/` its own task, but asked for `ui_development` *and* `code_generation`. No agent has both, so the UI task stayed READY without an agent (NEEDS_ATTENTION).
  - **Fix:** in a project plan, a task needing a profile's extra skill needs only those skills (`PlanProposal` normalizes before validation). The Frontend Developer keeps only `ui_development`, because selection's workload factor would otherwise hand it backend tasks while the Developer is busy.
  - Run 1's project stays stuck in the dev database (local data).
- **Run 2:** 5 tasks.
  - The first gate failed the new checks: no doctype, `/` returned 404 (static not mounted), no title or lang.
  - Rework added fixes for the UI and the API owners, and the gate then **passed compile, tests, web and ui**.
  - **COMPLETED, VERIFIED** package (10 files plus report, manifest and `AGENTFLOW_UI_PREVIEW.png`), about 3.5 minutes.
  - The screenshot shows the product grid and an empty cart.
- **Checks:** a full backend gate. Format, lint, mypy and alembic clean; `uv run pytest` 1360 passed, 2 skipped, 1 failed: `test_process_count_is_limited` raised `DOCKER_UNAVAILABLE` while the live run used Docker at the same time. Re-run alone, `test_sandbox.py` passed 12, skipped 1.

## Step 9.10 — web UI projects (ADR-0057, 2026-11-27)
- **Owner's request:** projects that create a basic UI/UX in HTML/CSS/JS; the full scope was chosen.
- **What was added:**
  - **Profile `python-3.12-web`:** FastAPI serves `/api/` and the static UI in `static/`. Its image `agentflow-sandbox/python-3.12-web:1` adds Playwright Chromium, html5lib and Node.js for `node --check`.
  - **Checks:** `compile` and `tests` as before, plus `web` (doctype, HTML parse errors, no external URLs, JS syntax) and `ui` (headless Chromium: console and page errors, failed or 4xx/5xx requests, title, `lang`, labelled form controls, full-page screenshot).
  - **Frontend Developer** built-in agent (`builtin://frontend/v1`, `ui_development`). The web profile allows that skill (`extra_task_skills`); prompt `software_plan/v6`.
  - **Preview:** the sandbox returns the screenshot (`collect`). It is stored as a `UI_PREVIEW` artifact (migration 0036) and linked from the `ui` check. The project page shows it (UI preview card), and a VERIFIED ZIP includes `AGENTFLOW_UI_PREVIEW.png`, named in the build report.
- **Bug found by the new test:** storing the preview flushed the run while it was half-updated (`ck_project_integrations_finished_unless_running`); the preview is now stored first.
- **Dev database:** migrated to 0036; `app.agents.seed` created "Frontend Developer".
- **Checks:**
  - Backend gate run alone: format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` 1357 passed, 2 skipped, 4 failed. The 4 failures were exact built-in lists and counts that still expected six agents. They were updated to seven, and their files were re-run: 92 tests passed, including all 10 RLS tests.
  - `tests/integration/test_web_ui_checks.py` (4 tests on the real image) passes.
  - Frontend: lint, typecheck, `npm test` 193/193, and `npm run build` passed.

## Step 9.8 — end-to-end journey and release v0.2.0 (ADR-0054)
- **Gap found by the journey:** software project tasks needed a person to pre-assign agents.
  - ADR-0054: on confirming a software project's plan (or replan), the platform pre-assigns each new task to the top-ranked eligible agent (`selection/v1`).
  - The stored rationale has no deciding person, and a `TASK_ASSIGNED` event is written with `automatic: true`.
  - General workflows are unchanged.
- **E2E:**
  - `frontend/e2e/projects.spec.ts` (journey 15): New project → plan → confirm (agents pre-assigned) → approve → start → the project page reaches Completed at 100% with a Verified package → the ZIP downloads, with its report, manifest and test file checked.
  - This runs on the real stack: API, Celery worker and Beat, the mock model, Git workspaces, and the Docker sandbox running compile and pytest.
  - `e2e/support/stack.ts` points `ARTIFACT_STORAGE_ROOT` and `PROJECT_WORKSPACE_ROOT` at an OS temp folder, emptied each run.
- **Regression found and fixed:** journey 8/9 still expected `deterministic/v1`. The verifier became v2 in Step 9.3, and Steps 9.3–9.7 did not run Playwright. Updated to v2.
- **Fix from Step 9.7:** the `Graph` import in `tests/integration/test_project_progress.py` (see the 9.7 correction).
- **Release:** version 0.2.0 (backend `pyproject.toml`, `uv.lock` and app version; frontend `package.json` and lock); CHANGELOG `[0.2.0]`; README "Software projects" section; local annotated tag `v0.2.0`, not pushed.

## Checks (Step 9.8)
- **Backend full gate** (every line inspected): `ruff format --check` (268 files), `ruff check`, `mypy app tests alembic` (no issues) and `alembic check` all clean; `uv run pytest` **1337 passed, 2 skipped** (31 min, under load).
- **Frontend:** `npm run lint` and `npm run typecheck` passed; `npm test` **191/191**; `npm run build` passed.
- **Playwright, full suite:** 17 passed and 1 failed (journey 8/9, the stale `deterministic/v1` expectation).
  - After the fix, `e2e/workflows.spec.ts` was re-run: 4/4 passed.
  - All **18 journeys** passed, including journey 15 (prompt to verified ZIP, 1.4 min).

## Phase 9 follow-ups (not started)
- **Automatic targeted rework** after a failed integration (ADR-0051 defers it).
- **Plan approval on the project page**, instead of the workflow controls.
- **More stack profiles.**
- **Live provider path** verification and real-provider prices.
- **Orphan file sweep** for artifacts and workspaces (ADR-0047).
- **Sandbox hardening** (gVisor or rootless Docker) before hosted use (ADR-0050).
- **OD-14, OD-19, OD-20.**

## Step 9.7 — project experience, progress and time remaining (ADR-0053)
- **Backend:**
  - `GET …/workflows/{id}/progress` (VIEWER, `app/services/progress.py`): progress weighted by effort, counting only verified (COMPLETED) work; integration and package milestones (15% and 5%); 100% only when truly done;
  - phases derived from stored state;
  - time remaining as a range from observed attempt durations per effort point (p25 to p75 × 1.5, ÷ parallelism) with a `none`/`low`/`medium`/`high` confidence;
  - `GET …/workflows?kind=SOFTWARE_PROJECT` filter.
- **Frontend** (`features/projects/`):
  - a **Projects** nav entry;
  - a list, **New project** (one prompt, advanced settings collapsed, `kind: SOFTWARE_PROJECT`, Idempotency-Key);
  - a project page that polls with backoff, showing: the phase badge, a progress bar (`role=progressbar`, "Estimate"), the time-remaining range with confidence (or an explanation), task counts and scopes, a needs-attention callout, integration runs (plain-text output), and deliverables (Verified or Partial, failed-package explanations, `<a download>` links to the artifacts API);
  - an ADMIN partial-package action with a confirmation.
  - Planning, approval and start stay on the existing workflow page ("Plan & controls").
- **Built by a delegated subagent** (frontend only); its diff was reviewed and every gate re-run here.

## Checks (Step 9.7)
- **Backend:** `tests/unit/test_progress.py` (4) and `tests/integration/test_project_progress.py` (2) pass. Full gate: format, lint and `alembic check` clean; `uv run pytest` **1337 passed, 2 skipped** (19 min 5 s, under concurrent frontend builds).
- **Correction (recorded in Step 9.8):** this step was committed with `mypy app tests alembic` reporting **1 error**, an implicit re-export of `Graph` in `tests/integration/test_project_progress.py`. Only the last lines of the gate output were checked. Fixed in Step 9.8 by importing `Graph` from its defining module.
- **Frontend** (run here from `C:\…\frontend`): `npm run lint` and `npm run typecheck` passed; `npm test` **191/191** (24 files, 17 new in `features/projects/projects.test.tsx`); `npm run build` passed, including the three new routes.
- **Not run:** Playwright E2E (Step 9.8).

## Step 9.6 — deliverable packaging (ADR-0052)
- **Trigger:** a PASSED integration completes the project and requests `project.package`. An ADMIN may request a package with `POST …/packages` (BLOCKED, PAUSED or COMPLETED software projects only).
- **Label:** decided from evidence. VERIFIED only for the commit of the latest PASSED integration; PARTIAL only on an admin's request (recorded).
- **Package** (`app/projects/packaging.py`):
  - Git-tracked files only, with path and link re-checks;
  - the denylist (real `.env`, keys and certificates, databases, logs, VCS, dependency and cache folders);
  - a secret scan (any hit: FAILED `SECRET_DETECTED`, a count only);
  - limits (2,000 files, 2 MiB per file, 50 MiB in total);
  - a reproducible ZIP under one folder, with `AGENTFLOW_BUILD_REPORT.md` and `AGENTFLOW_MANIFEST.json`, re-opened and verified.
- **Storage:** the archive and report are stored as artifacts inside a savepoint (a failure stores nothing). Migration `0034` adds append-only `project_packages` (RLS) and changes `artifacts.deleted_by_user_id` to RESTRICT, because the trigger made SET NULL impossible.
- **API:** `GET …/packages` (VIEWER) and `POST …/packages` (ADMIN). Downloads go through the artifacts API.
- **Tests:** `tests/unit/test_packaging.py` (36) and `tests/integration/test_project_packaging.py` (5):
  - an automatic VERIFIED package with its contents, report and manifest;
  - no automatic package without a pass;
  - an explicit PARTIAL package;
  - a committed secret refusing the package and storing nothing;
  - API rules.

## Checks (Step 9.6)
- **Full backend gate:** format, lint, `mypy app tests alembic` and `alembic check` all clean; `uv run pytest` **1331 passed, 2 skipped** (9 min 52 s).
- **Dev database:** upgraded to `0034` and roles re-provisioned.

## Step 9.5 — project integration gate (ADR-0051)
- **Checks:** `StackProfile.checks` are fixed sandbox commands:
  - python: `compileall`, then `pytest`;
  - node: `tsc --noEmit`, then `vitest run`, both with the image's dependencies linked in.
- **Trigger:** software projects no longer auto-complete. `reconcile_workflow` requests `project.integrate` when all required tasks are COMPLETED, and the apply job asks again after the last apply.
- **Job** (`app/projects/integration_job.py`, Celery `agentflow.integrate_project`):
  - claim (requires a RUNNING project with all work APPLIED and no live run; closes runs stale for over 30 minutes as `WORKER_LOST`);
  - execute (sandbox, no transaction);
  - finish (PASSED completes the workflow if the commit is unchanged; FAILED or NOT_RUN blocks it).
- **Guard:** the engine refuses COMPLETED for a software project without a latest PASSED integration (`INTEGRATION_REQUIRED`).
- **Records:** migration `0033` adds `project_integrations` (RLS; a trigger allows only one finishing update). The API offers `GET …/integrations` and `GET …/workspace-applications` (VIEWER).
- **Retry and fix:** resume the BLOCKED workflow (a new run on the current tree), or replan. Automatic targeted rework of the responsible task is deferred, because failures cannot be attributed to one task reliably.
- **Tests:** `tests/integration/test_project_integration.py` covers:
  - requests that wait until the last apply;
  - the mock project passing **real** sandbox checks (compile and pytest);
  - failure, block and resume-retry;
  - NOT_RUN blocking;
  - the completion guard;
  - single runs under duplicate requests;
  - API scoping.

## Checks (Step 9.5)
- **Targeted:** integration-gate, workspace, migration and RLS tests: 27 passed, plus the API scoping test.
- **Full backend gate:** format, lint, `mypy app tests alembic` and `alembic check` all clean; `uv run pytest` **1290 passed, 2 skipped** (7 min 5 s).
- **Dev database:** upgraded to `0033` and roles re-provisioned.

## Step 9.4 — Docker sandbox (ADR-0050)
- **Images:** `infrastructure/sandbox/<profile>/Dockerfile`, built locally with `scripts/sandbox.ps1 build`, tagged `agentflow-sandbox/<profile>:1`.
  - Bases are pinned by digest.
  - Python pins in `requirements.txt` were resolved in the base image on 2026-11-26.
  - Node uses a committed `package-lock.json` installed with `npm ci --ignore-scripts`.
  - Both run as non-root uid 10001.
  - `StackProfile.image` names each profile's image.
- **Runner** (`app/sandbox/runner.py`, `DockerSandbox.run`): a fresh container on a throwaway copy of the project, with:
  - regular files only (no links, `.git` or dependency folders);
  - `--network none`, `--read-only` with a tmpfs `/tmp`, `--cap-drop ALL`, `no-new-privileges`;
  - user 10001, pids, memory and CPU limits, a timeout with kill and remove;
  - no host environment, socket or other mounts;
  - capped, redacted output.

  It fails closed (`DOCKER_UNAVAILABLE`, `IMAGE_MISSING`, `IMAGE_REFUSED`); there is no host fallback and no pulls.
- **CI:** `backend-ci` builds both images before pytest, so the sandbox tests run there.
- **Tests:** `tests/integration/test_sandbox.py` runs real containers:
  - pass and fail detection, no network, a read-only root, non-root user;
  - source untouched, host secrets absent, timeout kill and cleanup, the process limit;
  - an offline TypeScript type check and test run;
  - fail-closed paths and redaction.

  The symlinked-source case skips on this machine (privilege).
- **Not yet:** nothing calls the sandbox until Step 9.5.

## Checks (Step 9.4)
- **Images:** both images were built (`scripts/sandbox.ps1 build`) and smoke-tested offline as uid 10001: `tsc 7.0.2`, `vitest 5.1.2`, `pytest 9.2.0`.
- **Targeted:** `tests/integration/test_sandbox.py`: 10 passed, 1 skipped (symlink privilege).
- **Full backend gate:** format, lint, `mypy app tests alembic` and `alembic check` all clean; `uv run pytest` **1283 passed, 2 skipped** (7 min 22 s).
- **CI:** the image build step was added; it is not yet run on GitHub (nothing pushed).

## Step 9.3 — project workspaces and file ownership (ADR-0049)
- **Verification:** `deterministic/v2` adds the `file_scope` check. A task with a scope must propose Developer files (`FILES_MISSING`), all inside its scope (`FILE_OUTSIDE_SCOPE`, reported as a count, never as paths). Rework has fixed sentences for both codes.
- **Contract v4:** `file_scope`, `stack_profile` and `dependency_files`.
  - `dependency_files` holds the accepted files of the dependencies' latest successful attempts (≤ 40 files, ≤ 120,000 characters).
  - These reach models inside `<task_contract>` only for scoped tasks.
- **Mock Developer:** scope-aware deterministic files (manifest, README, module, test) for both profiles.
- **Workspace** (`app/projects/workspace.py`):
  - one Git repository per project under `PROJECT_WORKSPACE_ROOT` (default `~/.agentflow/workspaces`, outside the repo);
  - each apply syncs the task's scope exactly: writes atomically and removes stale files of that scope;
  - every path is re-checked, and links and junctions are refused;
  - Git is hardened: no system or global config, empty hooks, no signing or credentials, `add --force`.
- **Apply job:** the engine writes `project.apply` when a software project's task reaches COMPLETED.
  - `apply_job.run` (Celery task `agentflow.apply_to_workspace`) locks the workflow and applies the latest successful attempt.
  - It records one append-only `workspace_applications` row per attempt (migration `0032`, RLS, worker SELECT/INSERT): APPLIED with commit, head and tree hash, or FAILED with a fixed code.
- **Tests:**
  - `test_project_workspace.py` (unit, 13);
  - `test_project_workspace.py` (integration, 3): a full chain through the real Developer runtime on the mock model, verification, semantic evaluation, apply and Git, with duplicate deliveries and the failure codes;
  - the verifier and contract version assertions were updated to v2 and v4, and the expected check lists now include the skipped `file_scope` check.

## Checks (Step 9.3)
- **Full backend gate:** format, lint, `mypy app tests alembic` and `alembic check` all clean.
  - `uv run pytest`: 1271 passed, 1 skipped, 1 failed. The failure was `test_execution_history_lists_attempts_with_agent_versions`, whose exact check list lacked the new skipped `file_scope` check.
  - After updating that expectation, `test_workflows_api.py` and both workspace test files were re-run: 46 passed.
- **Dev database:** upgraded to `0032` and roles re-provisioned.
- **Requirement:** Git must be on PATH for workers (it is, at 2.56.1).

## Step 9.2 — software project workflows and plan schema v2 (ADR-0048)
- **Kind:** migration `0031` adds:
  - `workflows.kind` (GENERAL by default) and `workflows.project_spec` (software projects only, check constraint);
  - `workflow_tasks.file_scope` and `effort_points` (1–13, check constraint).

  The API takes `kind` on creation and returns the new fields.
- **Stack profiles** (`app/projects/profiles.py`): `python-3.12` and `node-24-typescript`, each with fixed dependencies, shared files and test folders.
- **Scopes** (`app/projects/scope.py`): exact files or folders ending in `/`, compared case-insensitively, with the Developer path rules. `outputs._safe_relative_path` became the public `safe_relative_path`.
- **Plan schema v2:**
  - every task has a scope and an effort, and scopes are disjoint;
  - `unowned_shared_files()` reports the profile files no task owns;
  - version 1 stays as it was.
- **Planner:**
  - prompt `software_plan/v1` with `<stack_profiles>` as delimited data;
  - kind, profile and shared-file checks retry wrong-kind replies;
  - deterministic mock project plans and replans.
- **Confirmation:**
  - copies scope, effort and project;
  - refuses wrong-kind plans, profile changes, overlaps with kept tasks, and unowned shared files.
- **Tests:** the shared `jobs` fixture moved from `test_plan_generation.py` into `tests/integration/conftest.py`.
- **Not yet:** the frontend does not offer the kind (Step 9.7), and the contract does not yet carry the scope (Step 9.3).

## Checks (Step 9.2)
- **Targeted:** `tests/unit/test_project_plans.py` (20), `tests/integration/test_software_projects.py` (4) and `test_plan_generation.py` (18): 42 passed.
- **Full backend gate:** format, lint, `mypy app tests alembic` and `alembic check` all clean; `uv run pytest` **1255 passed, 1 skipped** (15 min 25 s).
- **Dev database:** upgraded to `0031` and roles re-provisioned.
- **Frontend:** unchanged in this step (the new response fields are additive).

## Step 9.1 — artifact storage (ADR-0047)
- **Storage:** `app/artifacts/storage.py` (`LocalArtifactStorage`), under `ARTIFACT_STORAGE_ROOT` (default `~/.agentflow/artifacts`; must be absolute and outside the repository).
  - Keys are `<workspace_id>/<artifact_id>` only; their containment is checked.
  - Symlinks and junctions are refused.
  - Writes are atomic and size-limited (`ARTIFACT_MAX_BYTES`, default 200 MiB) and hashed with SHA-256.
  - Reads verify size and SHA-256 first.
- **Records:** migration `0030` adds `artifacts`:
  - composite FKs, RLS tenant and platform policies, worker SELECT/INSERT/UPDATE;
  - a trigger that keeps identity immutable and allows only AVAILABLE → DELETED.
  - Only platform code creates artifacts (`app/artifacts/records.store_artifact`), and there is no upload API.
- **API:** `GET …/workflows/{id}/artifacts`, `GET …/artifacts/{id}` and `GET …/artifacts/{id}/download` (VIEWER), and `DELETE …/artifacts/{id}` (ADMIN).
  - Downloads are verified, served as attachments with `nosniff`, `no-store`, a sandbox CSP and `X-Checksum-SHA256`.
  - Storage keys and paths are never returned.
- **Not built:** an orphan-file sweep (tracked for 8.6) and automatic retention.

## Checks (Step 9.1)
- **Targeted:**
  - `uv run pytest tests/unit/test_artifact_storage.py`: 25 passed, 1 skipped (symlinked file: Windows needs a privilege; the directory case runs through a junction);
  - `tests/integration/test_artifacts.py`, `test_row_level_security.py` and `test_migrations.py`: 25 passed.
- **Full backend gate:** `ruff format --check`, `ruff check`, `mypy app tests alembic` and `alembic check` all clean; `uv run pytest` **1231 passed, 1 skipped** (18 min 29 s).
- **Smoke:** API on :8010 (`uvicorn … --port 8010`); `/health/live` returned 200 and an unauthenticated artifacts list returned 401; the server was stopped by PID.
- **Dev database:** upgraded to `0030` and roles re-provisioned.
- **Frontend:** unchanged in this step.

## Step 9.0 — rebaseline and product direction (ADR-0046)
- **Trigger:** the owner supplied `docs/AgentFlow_Claude_Code_Master_Playbook.txt` (2026-11-26). Its repository snapshot (HEAD at Step 1.8) was stale; the repository at `a1ca9cc` (Step 8.2) is the source of truth.
- **Gap found:** nothing writes, runs, integrates or packages generated code. Developer proposals and QA designs are never applied or executed, and artifact storage did not exist.
- **Decision:** Phase 9 (ADR-0046):
  - Step 8.3 becomes 9.1, and 8.4–8.7 follow Phase 9;
  - a project is a workflow kind;
  - agents still only propose, and the platform writes to a per-project Git workspace;
  - code runs only in a fail-closed Docker sandbox with curated stack images;
  - an integration gate is required for completion;
  - packaging is secure.
- **Environment re-established on this machine (2026-11-26):**
  - fresh clone of `origin/main` at `a1ca9cc` into `C:\Users\shivramm\project\AgentFlow`;
  - uv 0.13.10 installed with winget (not yet on PATH in already-open shells; binary in `%LOCALAPPDATA%\Microsoft\WinGet\Packages\astral-sh.uv_*`);
  - Node 26.13.1 (CI pins 24; `engines` is `>=24`);
  - new local `.env` with generated secrets;
  - infrastructure up, migrations at `0029`, roles provisioned, built-ins seeded, price list `2026-11-16.1` loaded.

## Checks (Step 9.0, baseline at `a1ca9cc` on this machine)
- **Backend:**
  - `uv run ruff format --check .` (226 files formatted), `uv run ruff check .` (passed) and `uv run mypy app tests alembic` (no issues);
  - `uv run alembic check` (no new operations);
  - `uv run pytest`: **1199 passed** in 17 min 25 s (12 third-party pydantic warnings from LiteLLM types).
- **Frontend:** `npm run lint`, `npm run typecheck` and `npm run build` passed; `npm test` **174/174** passed.
  - The first run, under load from the parallel backend suite, had one failure that did not reproduce.
  - Vitest must be run from a shell whose working directory uses an upper-case drive letter (`C:\…`). From `c:\…` every suite fails with "failed to find the current suite", because modules load twice.
- **Not run:** Playwright E2E (needs the full stack; it runs at Step 9.8).

## Completed steps
| Step | Commit message | Hash |
|---|---|---|
| 1.0 | `docs: establish AgentFlow implementation plan` | `16a9b59` |
| 1.1 | `chore: initialize AgentFlow monorepo` | `80e28ce` |
| 1.2 | `infra: add local PostgreSQL and Redis` | `9f8a550` |
| 1.3 | `feat(backend): establish API and infrastructure foundation` | `44eef4a` |
| 1.4 | `feat(database): add core AgentFlow schema and migrations` | `9543279` |
| 1.5 | `feat(auth): add authentication and workspace RBAC` | `7eded85` |
| 1.6 | `feat(agents): implement agent registry and versioning` | `baaedb9` |
| 1.7 | `feat(workflows): implement workflow and task management` | `82483e6` |
| 1.8 | `feat(execution): add reliable background execution with Celery` | `51e03f5` |
| 1.9 | `feat(frontend): add AgentFlow web application` | `b3cce86` |
| 1.9a | `feat(security): enable PostgreSQL row-level security` | `889d989` |
| 1.10 | `release: complete AgentFlow foundation v0.1.0` | `04f1bc1` (tag `v0.1.0`) |
| — | `ci: isolate unit-test settings from the environment and update actions` | `54dc11b` |
| — | `ci: pin astral-sh/setup-uv to v10.3.3` | `19f2604` |
| 2.1 | `feat(llm): add model gateway with usage records and mock adapter` | `d2aef8f` (pushed, CI ✔) |
| 2.2 | `feat(planning): add structured prompt analysis` | `8dffe47` (pushed, CI ✔) |
| 2.3 | `feat(planning): add versioned plan drafts with task decomposition` | `f1d8476` (pushed, CI ✔) |
| 2.4 | `feat(planning): add plan DAG validation and draft preview` | `8389c82` (pushed, CI ✔) |
| 2.5 | `feat(planning): confirm plan drafts into workflow tasks` | `83b7ccc` (pushed, CI ✔) |
| 3.1 | `feat(agents): add task contract, BaseAgent and structured submissions` | `61ac0ef` (pushed, CI ✔) |
| 3.2 | `feat(tools): add tool registry and server-side tool gateway` | `54bf1d4` (pushed, CI ✔) |
| 3.3 | `feat(llm): add LiteLLM provider adapter with usage capture` | `3abd85a` (pushed, CI ✔) |
| 3.4 | `feat(agents): add Research, Analyst, Writer and General agents` | `d51668f` (pushed, CI ✔) |
| 3.5 | `feat(agents): add Developer and QA agents without execution` | `46cb587` (pushed, CI ✔) |
| 3.6 | `feat(agents): add rule-based agent selection with stored rationale` | `3fbde4f` (pushed, CI ✔) |
| 3.7 | `feat(agents): file platform agent proposals with permission review` | `437faab` (pushed, CI ✔) |
| 4.1 | `feat(orchestration): add LangGraph workflow assessment graph` | `de4da58` (pushed, CI ✔) |
| 4.2 | `feat(orchestration): persist graph checkpoints in PostgreSQL` | `c7657ef` (pushed, CI ✔) |
| 4.3 | `feat(execution): surface and retry failed jobs and report worker health` | `c23c846` (pushed, CI ✔) |
| 4.4 | `feat(scheduling): dispatch by priority within slot limits and allow pre-assignment` | `77b61c4` (pushed, CI ✔) |
| 4.5 | `feat(execution): stop cancelled agents and recover work stranded by lost workers` | `a737bec` (pushed, CI ✔) |
| 4.6 | `test(execution): cover parallel and sequential execution across whole graphs` | `cd50ba2` (pushed, CI ✔) |
| 5.1 | `feat(verification): verify submissions deterministically and accept passing tasks` | `fdda86b` (pushed, CI ✔) |
| 5.2 | `feat(verification): add semantic evaluation with structured findings` | `7f7805a` (pushed, CI ✔) |
| 5.3 | `feat(verification): retry failed attempts with corrective instructions and reassign once` | `7ec5310` (pushed, CI ✔) |
| 5.4 | `feat(planning): replan the remaining work of paused or blocked workflows` | `0012bb7` (pushed, CI ✔) |
| 5.5 | `feat(verification): escalate exhausted work and let only platform verification accept tasks` | `f51f77f` (pushed, CI ✔) |
| 6.1 | `feat(interventions): add clarification and approval requests` | `92e5327` (pushed, CI ✔) |
| 6.2 | `feat(workflows): pause for decisions and resume safely` | `4ba0be9` (pushed, CI ✔) |
| 6.3 | `feat(interventions): expire approval requests and offer rejection choices` | `0386fba` (pushed, CI ✔) |
| 6.4 | `feat(interventions): audit approval decisions and authorize them per action` | `abb273c` (pushed, CI ✔) |
| 7.1 | `feat(usage): add pricing snapshots and link each model call to its price` | `b3db0ee` (pushed, CI ✔) |
| 7.2 | `feat(usage): compute and reconcile model costs and enforce budgets` | `ef2599a` (pushed, CI ✔) |
| — | `fix(validation): refuse text made only of whitespace` | `e1b89e6` (pushed, CI ✔) |
| 7.3 | `feat(analytics): break usage and costs down by workflow, agent and model` | `bbbaeb3` (pushed, CI ✔) |
| 7.4 | `feat(report): add a filterable event timeline and the execution report` | `8646e45` (pushed, CI ✔) |
| 7.5 | `feat(analytics): add latency, retry and failure metrics` | `ec97575` (pushed, CI ✔) |
| 8.1 | `feat(workflows): draw the task DAG with dependency chains and the critical path` | `04003a3` (pushed, CI ✔) |
| 8.2 | `feat(analytics): chart usage over time and complete the dashboard and report` | latest commit touching `docs/ADR/0045-analytics-and-report-ui.md` |

## Environment snapshot (2026-11-14)
| Item | Value |
|---|---|
| Repo | `C:\Users\shivramm\project\AgentFlow`, branch `main`; pushed to `origin` up to `04003a3` plus tag `v0.1.0` (owner-authorized) |
| Python / uv / Node / npm | 3.12.14 via uv 0.12.9 / Node 24.13.0 / npm 11.6.2 |
| Celery / kombu | 5.7.0 / 5.7.0 |
| Docker | 29.9.3 — `agentflow` stack healthy (Docker Desktop must be started first; it had stopped and was restarted in Steps 3.1 and 3.4) |
| Dev database | `agentflow` at `0029 (head)`, price list `2026-11-16.1` loaded; built-ins seeded; `agentflow_api` and `agentflow_worker` provisioned |
| Local `.env` | holds generated `WORKER_DB_PASSWORD` and (new) `API_DB_PASSWORD` (gitignored) |
| Port 8000 | Used by another local project (`easa`); smoke tests used 8010 |
| E2E | API :8011 (as `agentflow_api`), frontend :3100, database `agentflow_e2e` (reset each run), Redis DBs 2/3, installed Google Chrome |
| Frontend audit | `npm audit --omit=dev`: 0 vulnerabilities; dev-only: 8 moderate, all the existing `minimatch` chain via ESLint |
| Test HTTP client | `httpx2` 2.16.0 (replaces `httpx`, OD-10); `httpx` is back only as a LiteLLM dependency |
| LiteLLM | 1.109.1, imported by workers only when `MODEL_PROVIDER=litellm`; `.env` keeps the mock |
| LangGraph | 1.2.22 (with langchain-core 1.8.0 and langsmith 0.14.17), imported by workers only; LangSmith tracing disabled; checkpoints via `langgraph-checkpoint-postgres` 3.2.1 |

## Step 8.2 — analytics and final report UI (ADR-0045)
- **Owner decisions (2026-11-19):**
  - a daily usage chart, hand-built, with days cut in the viewer's time zone;
  - tokens and calls in the chart, costs in the tables;
  - the report's timeline from the existing events endpoint, no new report version;
  - the attempt success rate on the dashboard.
- **API:** `GET …/analytics/tokens` and `/costs` take `tz` (an IANA zone, validated, UTC by default) to cut days for `group_by=day`; responses carry `time_zone`. No schema change.
- **Analytics:** "Usage over time": tokens per day (7-day buckets past a month) with zero days, a readout on pointing or arrow keys, and a table view.
- **Dashboard:** "Usage, last 30 days" replaces the stale "not measured yet" note: calls, tokens, costs by basis, unpriced calls, and the attempt success rate ("Not measured", never 0%).
- **Report:**
  - requirements;
  - a static dependency graph sharing ADR-0044's arrows;
  - the execution timeline: the first 500 events, without `reason` text;
  - metrics.
- **Proposals list:** no more "No proposals" flash after a submission (the display nit from 7.5).
- **Tests:**
  - 1 integration test: days by time zone, invalid zones refused;
  - 7 unit tests for the series helpers;
  - component tests:
    - Analytics: the chart, zero days, keyboard readout, table, empty state;
    - dashboard card: 2;
    - report: 2 new;
    - proposals: the flash, shown to fail without the fix;
  - E2E journey 9 now checks the report's new sections, the dashboard card and the chart.
- **Visual check:** the chart, the dashboard card and the report graph were screenshotted from journey 9 and inspected.

## Checks last executed (Step 8.2)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the third run:**
  - backend: ruff format, ruff check, mypy (226 files), alembic check;
  - pytest **1199 passed**;
  - frontend: eslint, typecheck, Vitest **174**, Playwright **17 passed** (journey 9 extended), build.
- **The first run was stopped** by me at mypy (before any tests) to cache the zone list, which `available_timezones()` otherwise rescans per request.
- **The second run** failed only E2E journeys 12 and 14, both on "This workflow changed" right after "Start planning" (a stale revision while the page refreshed). This step does not touch them. `easa-llm-1` held about 400% CPU and the machine was at 100%. The owner idled it, and the third run passed with no change.
- **Deliberate-bug check** (restored byte-for-byte): cutting days in UTC whatever `tz` says fails the time-zone integration test. Separately, the proposals test fails without its fix.
- **Environment:** no servers were left running after E2E.

## Step 8.1 — workflow DAG visualization (ADR-0044)
- **Owner decisions (2026-11-19):**
  - a hand-built SVG on the existing stage layout, no new dependency;
  - selecting a task highlights its whole upstream and downstream chain and opens its details and attempts;
  - a "Show critical path" toggle;
  - it replaces the workflow's Dependencies tab only; the plan-draft preview keeps its stages.
- **Graph helpers** (`features/workflows/graph.ts`): `upstream` and `downstream` (transitive), `criticalPath` (the longest chain of unfinished required tasks; ties by priority, then title; cycle-guarded) and `layoutGraph` (stages as columns, one barycentre pass ordering the rows, an edge per dependency).
- **Dependencies tab** (`dependency-graph.tsx`):
  - cards in stage columns, joined by SVG arrows (decorative; the "After: …" line carries the same facts);
  - selecting a card highlights its chain, fades the rest and opens a "Task details" panel: status, required, priority, agent, skills, what it waits on (directly and in all), what waits on it, and its attempts (`ExecutionsPanel`);
  - "Show critical path" marks the chain's cards and edges and states it as text.

  Read-only; no backend change.
- **Tests:**
  - 6 unit tests for the graph helpers;
  - 4 component tests: arrows and card text, chain selection and the details panel, the critical path, the empty and finished cases;
  - E2E journey 7 now selects a task, checks its details, closes them and shows the critical path.

## Checks (Step 8.1)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (226 files), alembic check;
  - pytest **1198 passed**;
  - frontend: eslint, typecheck, Vitest **161** (10 new), Playwright **17 passed** (journey 7 extended), build.
- **An earlier run was cut off** at 12% of pytest when Docker Desktop stopped. Docker was restarted, the one orphan test database it left (no connections) was dropped, and the rerun above passed.
- **Deliberate-bug check** (restored byte-for-byte): making `upstream` stop at direct dependencies fails the transitive unit test and the chain-selection component test.
- **Environment:** no servers were left running after E2E.

## Step 7.5 — latency, retry and failure metrics (ADR-0043)
- **Owner decisions (2026-11-19):**
  - exact median, 95th percentile and maximum, plus the mean;
  - the retry rate is attempts after a task's first, over all attempts;
  - breakdowns by agent, model and tool;
  - a measurement counts in the period it finished, and cancelled attempts are kept out of failure rates.
- **API:** `GET /workspaces/{id}/analytics/metrics` (VIEWER+, ADR-0041 ranges), computed in SQL from stored records (`app/services/metrics.py`):
  - model calls: by status, failure rate, latency, per model;
  - agent attempts: finished by status, in flight, failure rate (cancelled excluded), retry rate, duration, per agent;
  - tasks: completed, accepted on the first attempt;
  - verification pass rates, deterministic and semantic;
  - tool calls: failure and denial rates, duration, per tool;
  - workflows: finished by status, in flight, run time.

  Rates carry numerator and denominator, null when unmeasured. Distributions carry unit, samples and exact `percentile_cont` p50/p95, max and mean. No schema change.
- **Frontend:** a "Reliability and latency" section on the Analytics page: rates as "25% (1 of 4)", distributions as "median · 95th · max (samples)", "Not measured" when empty, tables per agent and model.
- **Tests:**
  - 4 integration tests: known records with exact counts, rates and interpolated percentiles; null when nothing was measured; the range deciding what counts (including a 40-day-old attempt); roles and isolation;
  - 2 unit tests;
  - 1 new component test (the analytics page test answers `/metrics`).

## Checks (Step 7.5)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the second run:**
  - backend: ruff format, ruff check, mypy (226 files), alembic check;
  - pytest **1198 passed**;
  - frontend: eslint, typecheck, Vitest **151**, Playwright **17 passed**, build.
- **The first run** failed only E2E journey 5 (agent proposals, untouched by this step). Its proposal was saved, but the refreshed list did not arrive within 15 s. Another local project's LLM container (`easa-llm-1`) held about 490% CPU. The owner idled it and the second run passed.

  Seen meanwhile: while the proposals list refetches after a submission, it briefly shows the previous filter's "No proposals" under the success toast (a display nit; noted for Phase 8 UI work).
- **Deliberate-bug check** (restored byte-for-byte): counting cancelled attempts in the attempt failure rate fails the exact-metrics test.
- **Environment:** no servers were left running after E2E.

## Step 7.4 — event timeline and execution report (ADR-0042)
- **Owner decisions (2026-11-19):**
  - the report is available any time, labelled "In progress" until finished;
  - it is generated on read;
  - accepted deliverables are included as capped plain text;
  - it is a printable page plus JSON.
- **Timeline:**
  - `app/workflows/event_categories.py` gives every event type one category (status, planning, verification, people, recovery), with a completeness test;
  - `GET …/events` takes `task_id` and `category`;
  - the Timeline tab groups by day, filters by category and task (`filterEvents`), and describes every event type in plain text.
- **Report:** `GET …/workflows/{id}/report` (VIEWER, `report/v1`, `app/services/report.py`) is composed from stored records only:
  - request and plan;
  - tasks with dependencies and agents;
  - every attempt with verification outcomes and issue codes (never findings);
  - accepted deliverables (plain text, 20,000 characters each, `truncated`);
  - failures and recovery (retries, failed attempts, reassignments, escalations, expired requests, failed jobs, pauses with reasons);
  - human interventions (decisions and roles, without people's free text);
  - metrics (counts and elapsed time);
  - costs, reconciliation and usage by task, agent and model.

  `final` is true once the workflow ends. A report page (`/workflows/{id}/report`, linked from the workflow, with a "Report" breadcrumb) prints cleanly.
- **Fix to 7.3 (found by the report test):** semantic evaluations record the attempt they judge, so the analytics counted their cost as the evaluated agent's, against ADR-0041. Calls whose purpose is the platform's (`PLATFORM_PURPOSES`, checked against the jobs' constants) now always count as `platform:<purpose>`, also in the overview's agent count.
- **Tests:**
  - 4 integration tests: a finished workflow driven through the real jobs (failed attempt, automatic retry, deterministic verification, semantic evaluation) and its full report; an in-progress report; roles and isolation; timeline filters by task and category;
  - unit tests (category completeness and partition; platform purposes);
  - 6 component tests (timeline descriptions, filtering, day groups; report sections, plain text, in progress);
  - E2E journeys 8–9 open the finished workflow's report.
- **Test changed (intended):** none removed. The timeline keeps its list name and `describeEvent` output for existing cases.

## Checks (Step 7.4)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the first run:**
  - backend: ruff format, ruff check, mypy (222 files), alembic check;
  - pytest **1192 passed**;
  - frontend: eslint, typecheck, Vitest **150**, Playwright **17 passed** (journeys 8–9 open the report), build.
- **Deliberate-bug check** (restored byte-for-byte): marking every report final fails the in-progress report test.
- **Environment:** no servers were left running after E2E.

## Step 7.3 — usage and cost analytics (ADR-0041)
- **Owner decisions (2026-11-19):**
  - the handoff's paths, under the workspace;
  - Viewer and above may read;
  - calls no agent made count as "platform" by purpose;
  - a basic Analytics page now, Phase 8 polishes it.
- **Service** (`app/services/analytics.py`): one SQL aggregation over the workspace's `llm_usage`, grouped by key, currency and cost basis.
  - Keys: workflow, task, agent (through `agent_executions`; `platform:<purpose>` when no agent made the call), model (provider/model), purpose, or UTC day.
  - It is folded into rows of calls, unpriced calls, tokens and per-currency actual, estimated and mock costs (never added together).
  - Labels come from the workspace's rows ("Removed …" when gone).
  - Rows are ordered by calls and capped by `limit` (`truncated`); totals cover the whole range.
  - The range is `from`/`to` with a time zone, at most 366 days, defaulting to 30 days (else 422 `ANALYTICS_RANGE_INVALID`).
- **API** (VIEWER+, under `/workspaces/{id}/analytics`): `GET /overview`, `/costs?group_by=`, `/tokens?group_by=`, `/agents`, and `/workflows/{workflow_id}` (by task, agent and model). No schema change.
- **Frontend:** an "Analytics" sidebar page with these parts:
  - ranges of 7, 30 or 90 days or a year;
  - the overview;
  - tables by workflow, agent and model, one column per cost basis, "—" for unpriced groups, names as plain text, and workflow links.

  Navigation E2E covers the new page.
- **Tests:**
  - 11 integration tests: overview totals; every grouping adds up to the overview (scenario 17); attribution to workflows, agents (and platform purposes) and models; tokens and per-workflow endpoints; range filtering and refused ranges; roles and workspace isolation; truncation;
  - 6 unit tests (ranges, totals keeping currencies and bases apart);
  - 4 component tests.

## Checks (Step 7.3)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the first run:**
  - backend: ruff format, ruff check, mypy (217 files), alembic check;
  - pytest **1185 passed**;
  - frontend: eslint, typecheck, Vitest **145**, Playwright **17 passed** (navigation now visits Analytics), build.
- **Deliberate-bug check** (restored byte-for-byte): making the join to attempts an inner join silently drops every call no agent made; 5 analytics tests fail. The "adds up" tests alone would not catch it, since the overview shrinks the same way, but the overview's exact totals do.
- **Environment:** another local project's containers (`easa`) were running alongside; no servers were left running after E2E.

## Fix — text made only of whitespace (owner request, 2026-11-18)
- **The bug (pre-existing, found in 6.1):** fields declared with `StringConstraints(min_length=1, strip_whitespace=True)` accepted a value of only spaces or tabs and stored it empty, because the strip runs after the length check. The frontend's task form already refused blank titles; the API did not.
- **Fix:** one shared check, `schemas.agents.not_blank`, runs after stripping on every such field:
  - task titles (`Title`);
  - task deliverables;
  - agent names (`AgentName`);
  - agent submission text: `summary`, every `Text` item (assumptions, limitations, open questions, approval reasons, risks, consequences) and the approval request's `action`.

  Blank values are now refused (422 for the API; invalid output, so `INVALID_SUBMISSION`, for agents), and surrounding spaces are still trimmed. The 6.1 answer field already had its own check.
- **Behaviour change (intended, owner-approved):** an agent reply with blank text in those fields is now an invalid submission, which a model runtime gets one corrective retry for, instead of being stored with empty text.
- **Tests:**
  - unit: blank titles refused on create and update and trimmed; blank agent names; blank submission summary and items; blank approval action and reason;
  - integration: the API refuses blank titles on create and edit and keeps the stored title; blank deliverables are refused.
- **Deliberate-bug check** (restored byte-for-byte): making `not_blank` accept everything fails 11 of these tests across every field.
- **Environment:** a gate run I stopped part-way left two disposable test databases (`agentflow_test_*`) whose grants blocked the test roles' teardown. I confirmed they had no connections and dropped them, as the test fixture itself does.
- **Checks:** full gate (`check.ps1 -E2E`) ✔, exit 0, on the first run:
  - backend: ruff format, ruff check, mypy (212 files), alembic check;
  - pytest **1168 passed**;
  - frontend: eslint, typecheck, Vitest **141**, Playwright **17 passed**, build.

## Step 7.2 — cost calculation, reconciliation and budgets (ADR-0040)
- **Owner decisions (2026-11-18):**
  - cached input uses the cached price, or the input price without one;
  - reaching the budget pauses once;
  - a budget in another currency is not comparable and not enforced;
  - actual plus estimated spend counts, and mock never does.
- **Cost per call:**
  - `app.llm.costing` (pure, API-safe) computes input, output and total cost in decimals, rounded half up to 8 places, only when both counts were reported;
  - `cost_basis` is `actual`, `estimated` or `mock` (migration `0029`, with a check tying it to the costs);
  - `record_model_call` writes the costs with currency, pricing version and basis when it records the call;
  - failed or invalid-output calls with reported usage are costed (billed); calls without a price or counts stay unpriced;
  - the migration costs usage already linked to a price, with the same rule in SQL.
- **Reconciliation:** `costing.workflow_costs` recomputes every priced call from its own snapshot and compares costs, currency, version and basis. `GET …/workflows/{id}/costs` (VIEWER) returns:
  - calls by status, unpriced calls and tokens;
  - totals per currency and basis (never added together);
  - the budget status;
  - `checked_calls`, `mismatched_calls` and `reconciled`.
- **Budgets** (handoff scenario 13, beyond the plan's wording by owner decision): `engine.pause_at_budget` pauses a RUNNING workflow once its counted spend (above zero, in its own currency) reaches `budget_limit`, with the new `PauseReason.BUDGET_REACHED`, once.
  - The runner checks after each attempt.
  - The recovery sweep checks every minute (`paused_at_budget`), which also catches planning and evaluation calls.
- **Frontend:**
  - "Budget spent" now shows counted spend against the budget, "not comparable" or "No budget set";
  - a "Model costs" card (actual, estimated and mock apart, calls, unpriced, tokens, reconciliation);
  - the pause banner explains budget pauses.
- **Tests:**
  - 5 integration tests: each basis and the exact amounts; totals and reconciliation, including a tampered cost; the budget pause once through the sweep, with mock not counting and estimates counting; a budget in another currency; the runner's check after an attempt;
  - a migration backfill test;
  - 5 unit tests (formula, cached tokens, rounding, missing counts, bases);
  - 6 component tests, and the budget pause added to the pause-banner test;
  - E2E journey 6 now checks "€0.00 of €125.50" and the empty cost card.
- **Tests changed (intended):**
  - the 7.1 placeholder "no cost yet" now asserts the computed cost;
  - E2E journey 6's "Not measured yet (Phase 2)".

## Checks last executed (Step 7.2)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the second run:**
  - backend: ruff format, ruff check, mypy (212 files), alembic check;
  - pytest **1156 passed**;
  - frontend: eslint, typecheck, Vitest **141**, Playwright **17 passed**, build.
- **The first run** passed everything except E2E journey 5 (agent proposals, untouched by this step). It hit the 90 s test timeout after the proposal was saved, while the machine was at 100% CPU and E2E took 17 min instead of about 8.
- **Deliberate-bug check:** counting mock spend toward budgets first went unnoticed, because the test price list priced the mock at zero. The test list now gives the mock model a non-zero (still mock) price, and the same change then fails the budget test (restored byte-for-byte).

  That test-only change was re-checked with ruff format, ruff check, mypy (212 files) and the cost suite (5 passed). It came after the green gate, which it does not affect.
- **Environment:**
  - Docker Desktop had stopped and was restarted;
  - the dev DB is at `0029`;
  - no servers were left running after E2E.

## Step 7.1 — pricing snapshots and the usage tracker (ADR-0039; resolves OD-21)
- **Owner decisions (2026-11-16):**
  - prices come from a curated file in the repository;
  - they are platform-wide;
  - the mock provider is priced at zero and labelled mock;
  - counts a provider does not report are marked estimated.
- **Snapshots:**
  - `pricing_versions` and `model_prices` (migration `0028`): immutable (triggers refuse updates and deletes), not workspace data, so no RLS;
  - the API and workers may only read them (`roles.API_READ_ONLY_TABLES`, worker SELECT).
- **Loading:**
  - `uv run python -m app.llm.pricing load` loads `app/llm/pricing.json`, which is strictly validated: non-negative decimal prices per million tokens, ISO currency, an aware `effective_from` and a per-provider `reports_usage`;
  - an unchanged file is a no-op; a changed file under a loaded label is refused (`PricingVersionConflictError`);
  - the version in force is the latest effective one;
  - loading was added to CI, the E2E stack and the README.
- **Usage tracker:** `services.usage.record_model_call` now links each call to the price in force for its provider and model (`llm_usage.model_price_id`, NULL when none) and records `usage_source`:
  - `reported` only when the price list says the provider reports usage;
  - `estimated` when counts are present for any other provider, including ones the list does not know;
  - `not_reported` when no counts are present.

  Existing rows were backfilled. Costs stay NULL for 7.2.
- **API:** `GET /pricing` (any signed-in user; 404 `PRICING_NOT_LOADED` before a load).
- **The price list:** only the mock provider is priced (zero, `mock: true`); `ollama` is listed as not reporting usage. No real prices were invented: the owner adds them in a new version.
- **Tests:**
  - 6 integration tests (load, idempotent reload and version conflict, immutability, linking and usage sources across versions, read-only grants, the API, the repository file);
  - 4 unit tests (file validation, content hash, usage sources).
- **Tests changed (intended):**
  - the usage-constraint test supplies the now-required `usage_source`, so each case still fails only on its own constraint;
  - the table lists (migrations, RLS);
  - the price tables added to the workspace-scope exemptions, with their reason (the first gate run failed on that).

## Checks (Step 7.1)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the third run:**
  - backend: ruff format, ruff check, mypy (206 files), alembic check;
  - pytest **1145 passed**;
  - frontend: eslint, typecheck, Vitest **135**, Playwright **17 passed**, build.
- **Earlier runs:**
  - run 1 failed on the workspace-scope exemption test (fixed);
  - run 2 passed the backend, but 4 Vitest tests timed out at 5 s, two of them untouched since earlier steps. Another local project's CLI job (`easa`, `app.cli evaluate-access`) held the CPU at 90–100%. Run alone under the same load, all 135 passed; run 3 passed in full.
- **Deliberate-bug check** (restored byte-for-byte): treating unlisted providers as reporting usage labels estimates as reported, and fails both the integration and the unit test.
- **Environment:**
  - the dev DB is at `0028`, the price list `2026-11-16.1` is loaded, and the roles are re-provisioned;
  - no servers were left running after E2E.

## Step 6.4 — approval audit records and per-action authorization (ADR-0038)
- **Owner decisions (2026-11-16):**
  - the role needed follows the agent's risk;
  - the workflow's creator may decide when their role allows;
  - the history shows on each request and on a workspace page;
  - the audit keeps the rejection note.
- **Audit:** `approval_decisions` (migration `0027`: RLS, a trigger refusing updates, worker SELECT/INSERT) holds one immutable row per decided APPROVAL request:
  - the decision, `then` and note;
  - the required role;
  - the decider and their role, or `expired` with neither;
  - the asking `execution_id`;
  - `action_fingerprint` (SHA-256 of what was shown, `engine.action_fingerprint`).

  `engine.resolve_intervention` writes it for every decision path (endpoints, the workflow's buttons, expiry); callers pass `decided_role`.
- **Binding:** `rework.previous_attempt_approvals` passes an approved action on only when its record exists, approves and still matches the request's fingerprint. A later attempt never inherits it.
- **Per-action authorization:** `human_interventions.required_role` is set on open: plan approvals need ADMIN; agent requests need OWNER when the version is granted a HIGH-risk tool (`runner.approval_role`), else ADMIN. It is backfilled for existing approvals and checked by a constraint. The service refuses lower roles with 403 `INSUFFICIENT_ROLE`.
- **API:** `GET /workspaces/{id}/approvals` (ADMIN); requests carry `required_role` and `decision_record` (with `by_workflow_creator`).
- **Frontend:**
  - requests show the role they need ("An owner approves…") and the audit line (role, creator, fingerprint);
  - a new "Approval history" page (ADMIN), linked from Requests.
- **Tests:**
  - 6 integration tests: records for every path with role, fingerprint and attempt; the approvals list is admin-only and workspace-scoped; records are append-only; an approval reaches the next attempt only; a changed request loses its approval; OWNER is needed for HIGH-risk agents (scenario 11);
  - unit tests for the fingerprint and `approval_role`;
  - 4 component tests;
  - journey 13 extended to the Approval history page.
- **Tests changed (intended):** the expected table lists (migrations, RLS).

## Checks (Step 6.4)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the first run:**
  - backend: ruff format, ruff check, mypy (198 files), alembic check;
  - pytest **1131 passed**;
  - frontend: eslint, typecheck, Vitest **135**, Playwright **17 passed** (journey 13 now reaches the Approval history), build.
- **Deliberate-bug check** (restored byte-for-byte): disabling the service's per-action role check lets an admin approve a HIGH-risk agent's request (200, not 403), and the scenario 11 test fails.
- **Environment:**
  - the dev DB is at `0027` and the roles are re-provisioned;
  - no servers were left running after E2E.

## Step 6.3 — expiring approval requests and rejection choices (ADR-0037)
- **Owner decisions (2026-11-16):**
  - agents' approval requests expire after 24 h;
  - expiry counts as a rejection;
  - admins may reject with "finish without it" or "stop the task";
  - an optional rejection note that only people see.
- **Expiry:**
  - `Settings.intervention_approval_ttl_hours` (`INTERVENTION_APPROVAL_TTL_HOURS`, default 24, in `.env.example`); the worker passes it to `runner.finish(approval_ttl=)`, which sets `expires_at`;
  - the recovery sweep's new `expire_request` (report field `expired_requests`) re-checks under the workflow lock and applies the rejection through the engine;
  - the request becomes EXPIRED (migration `0026` extends the status check; its downgrade turns EXPIRED into WITHDRAWN), the next attempt gets `REJECTED_INSTRUCTION`, and a decision pause resumes.
- **Rejection choices:**
  - `POST …/reject` takes `{then: "retry" | "stop", note}`; `stop` escalates the task (USER, `APPROVAL_REJECTED`) and opens MANUAL_RECOVERY;
  - plan approvals take a note but refuse `stop` (409);
  - notes stay in `resolution`: not in events (which gained only the fixed `then`), not sent to agents.
- **One decision path:** `engine.decide_agent_action`, used by the service and the sweep.
- **New edges:** WAITING_APPROVAL → ASSIGNED (SYSTEM) and → ESCALATED (USER).
- **Frontend:**
  - open requests show when they expire and what expiry does;
  - "Reject…" opens a dialog: then-choice for agent requests, and an optional note "shown on the request; never sent to agents";
  - expired and stopped requests and notes are shown;
  - Requests page gains an Expired tab.
- **Tests:**
  - 4 integration tests (expiry through the sweep resumes a paused workflow and retries without the action; a decided request does not expire; reject-and-stop with a note kept out of events; plan rejections take a note but cannot stop);
  - the 24 h expiry asserted on new requests;
  - 3 component tests.
- **Test changed (intended):** the state machine test, for the two new edges.
- **Not covered by E2E:** expiry needs a clock in the past, so it is tested through the sweep only.

## Checks (Step 6.3)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the first run:**
  - backend: ruff format, ruff check, mypy (196 files), alembic check;
  - pytest **1123 passed**;
  - frontend: eslint, typecheck, Vitest **131**, Playwright **17 passed**, build.
- **Deliberate-bug check** (restored byte-for-byte): making the sweep ignore `expires_at` expires a request that is not yet due, and the expiry test fails.
- **Environment:**
  - the dev DB is at `0026` and the roles are re-provisioned;
  - no servers were left running after E2E.

## Step 6.2 — pausing for decisions and resuming safely (ADR-0036)
- **Owner decisions (2026-11-16):**
  - approval-required workflows only pause for agents' requests;
  - the platform resumes automatically when that is safe;
  - today's deadline rule stays;
  - a person may add an optional reason when pausing.
- **Model:** migration `0025` adds `workflows.pause_reason` (`USER`, `DEADLINE_PASSED`, `AWAITING_DECISION`), `paused_by_user_id`, `paused_at` and `pause_note`.
  - A check constraint ties PAUSED to having a reason and a time.
  - Workflows already paused are backfilled from their latest pause event.
- **Engine:**
  - `transition_workflow(..., user_id=, pause_reason=)` sets the pause fields and clears them on leaving PAUSED;
  - a platform pause must name its reason;
  - people's transitions carry `user_id` in their event, and leaving a pause records which pause it was;
  - `pause_for_decision` (called by the runner when an agent asks, approval-required RUNNING workflows only) and `resume_after_decisions` (called whenever a task leaves WAITING_APPROVAL) resume a workflow paused for `AWAITING_DECISION` once no agent request in it is open. They never lift a person's or the deadline's pause.
- **Callers:**
  - the recovery sweep's deadline pause names `DEADLINE_PASSED`;
  - the user transition and plan-approval decisions pass the user.
- **API:** `WorkflowResponse` gains the four pause fields.
- **Frontend:**
  - a "Paused" banner (who or what, when, the person's note as plain text, what resuming does);
  - "Pause" now confirms, with an optional reason.
- **Tests:**
  - integration (scenario 10 end to end through the runner: an agent's request pauses an approval-required workflow and the admin's approval resumes it and dispatches the next attempt; autonomous workflows keep running; a person's pause is never lifted; cancelling the waiting task resumes; the deadline pause names its reason);
  - a migration backfill test;
  - 5 component tests;
  - E2E journey 14 (pause with a reason, see the banner, resume).
- **Test changed (intended):** the events test expects `user_id` on a person's workflow transition.

## Checks (Step 6.2)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the first run:**
  - backend: ruff format, ruff check, mypy (195 files), alembic check;
  - pytest **1119 passed**;
  - frontend: eslint, typecheck, Vitest **128**, Playwright **17 passed** (new journey 14), build.
- **Deliberate-bug check** (restored byte-for-byte): letting `resume_after_decisions` lift any pause, not only `AWAITING_DECISION`, fails the test that a person's pause is never lifted.
- **Environment:**
  - the dev DB is at `0025` and the roles are re-provisioned;
  - the dev DB had no paused workflows, so the backfill is covered by the migration test;
  - no servers were left running after E2E.

## Step 6.1 — requests for people (ADR-0035)
- **Owner decisions (2026-11-16):**
  - all four sources (analysis questions, plan approval, agents' approval requests, escalations);
  - answers feed the next plan or replan draft, and nothing pauses;
  - members answer, admins approve or reject, responders recorded;
  - a Requests inbox plus "Needs your input" on the workflow page;
  - an agent's request is followed by a new attempt either way, and it counts.
- **Model:** `human_interventions` (migration `0024`) with:
  - RLS tenant and platform policies;
  - worker grants SELECT/INSERT/UPDATE;
  - a unique `(workflow_id, source_key)`;
  - the `INTERVENTION_OPENED`/`INTERVENTION_RESOLVED` events (identifiers only).
- **Engine** (`open_intervention`, `resolve_intervention`, `close_interventions`, and hooks in both transition functions):
  - entering AWAITING_APPROVAL opens a plan approval; leaving withdraws it unless decided;
  - reaching ESCALATED opens MANUAL_RECOVERY, which acting on the task resolves (attributed: assign, cancel and removal now pass the user id);
  - leaving WAITING_APPROVAL withdraws an undecided agent request;
  - a terminal workflow withdraws everything still open.
- **Sources:**
  - `analysis.finish` opens one CLARIFICATION per ambiguity and withdraws the previous analysis's open questions;
  - the plan job passes the current analysis's answers in a delimited `<clarifications>` section (`plan_generation/v2`, `replan/v2`);
  - `AgentSubmission.approval_request` makes the runner park the task in WAITING_APPROVAL and open an APPROVAL request.
- **Decisions** (`app/services/interventions.py`, router `/workspaces/{id}/interventions`):
  - list, get;
  - answer (MEMBER);
  - approve/reject (ADMIN);
  - plan approval moves the workflow to READY or PLANNING;
  - an agent's request starts the next attempt by the same agent (WAITING_APPROVAL → ASSIGNED, new edge), with `approved_actions` (contract v3) or `rework.REJECTED_INSTRUCTION`;
  - after the last allowed attempt it escalates instead (WAITING_APPROVAL → ESCALATED, SYSTEM, new edge).
  - The workflow's own approve and send-back buttons resolve the plan request with the same, attributed decision.
- **Supporting changes:**
  - `MAX_ATTEMPTS_PER_TASK` moved to `state_machine.py`, so the API applies the limit without importing worker code; the runner re-exports it;
  - `close_interventions` checks each row's loaded status, because sessions do not autoflush and a request closed earlier in the same transaction would otherwise be closed twice;
  - graph `orchestration/v5` gives WAITING_APPROVAL its own step, `approve_actions`.
- **Frontend:**
  - a "Requests" sidebar page (Open/Resolved/Withdrawn/All, paginated);
  - "Needs your input" on the workflow page;
  - members answer and admins approve or reject, with the agent's reason, risks, consequences and what each decision leads to, all as plain text;
  - the requirements panel points to them.
- **Tests:**
  - 10 integration tests (each source, decisions and roles, attribution, withdrawals, the attempt limit, workspace isolation, the worker's grants);
  - unit tests (the approval request schema, contract v3 note, rejection sentence, planner v2 delimiting, graph v5, the new edges);
  - 8 component tests (including "Needs your input" staying on screen while it refreshes);
  - E2E journey 13 (answer the analysis's question, find it on the Requests page) and Requests added to the navigation journey.
- **Tests changed (intended):**
  - version pins (planner v2, contract v3, graph v5);
  - the expected table lists (migrations, RLS);
  - the transition matrix;
  - the escalation tests now pick the escalation event, since an INTERVENTION_OPENED event follows it.
- **Found:** blank-only text passes `Annotated[SafeText, StringConstraints(min_length=1, strip_whitespace=True)]`, because the strip runs after the length check. Answers now have their own non-blank check. The same pattern on task titles is pre-existing and listed below.

## Checks (Step 6.1)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (194 files), alembic check;
  - pytest **1114 passed**;
  - frontend: eslint, typecheck, Vitest **123**, Playwright **16 passed** (new journey 13), build.
- **Earlier gate runs failed twice, both fixed at the cause:**
  - the new answer component test typed key by key and passed 5 s; it now pastes the same text, and its assertions are unchanged;
  - journeys 7 and 12 could not click a task menu. "Needs your input" refetched under a new key on every poll and blinked out, shifting the page. It now keeps the previous result while refreshing, and a component test covers that (it fails without the fix).
- **A run overlapped with a second pytest session.** The two sessions share the test database roles, so that run errored. The affected tests passed when rerun alone. Never run two sessions at once.
- **Deliberate-bug checks** (each restored byte-for-byte):
  - removing `close_interventions`' loaded-status filter makes both plan-approval tests fail (an admin's approval is overwritten as WITHDRAWN in the same transaction);
  - removing `keepPreviousData` from "Needs your input" fails the new component test.
- **Environment:**
  - the dev DB is at `0024` and the roles are re-provisioned;
  - no servers were left running after E2E.

## Step 5.5 — escalation and platform-only acceptance (ADR-0034)
- **Owner decisions (2026-11-15):**
  - exhausted attempts escalate;
  - policy failures escalate;
  - pause at the deadline;
  - acceptance is enforced by the engine and the database.
- **Escalation:**
  - the third failure (runner, deterministic checks, semantic evaluation) and a lost worker's last attempt (recovery) now go to ESCALATED instead of FAILED;
  - `schedule_rework` escalates `NOT_RETRIED` failures (reason `POLICY_FAILURE`, with the codes);
  - attempts people add beyond three escalate again when they fail.
- **Bug fixed:** reassigning an ESCALATED task did not advance `attempt_count` (only REWORK_REQUIRED retries did). An escalated task whose attempt was not counted (evaluation unavailable, Step 5.2) would therefore have reused an attempt number at the next claim, breaking the unique constraint. `assign_agent` now takes the larger of the counted attempts (plus one for a rework retry) and `repository.max_attempt_number`. A new API test proves attempt 2 follows, and the existing retry test still holds.
- **Deadlines:** the recovery sweep pauses an overdue RUNNING workflow once (SYSTEM, `DEADLINE_PASSED`, `paused_at_deadline` in the report), and never again after people resume it.
- **Acceptance:**
  - `engine._require_platform_acceptance` refuses COMPLETED unless the latest successful attempt has PASSED `deterministic` and `semantic` results;
  - migration `0023` adds the trigger `workflow_tasks_platform_acceptance`, enforcing the same for every write;
  - the semantic job flushes its result before completing the task, which the new guard found missing.
- **Tests changed (intended behaviour changes):**
  - the exhausted-attempt tests (bounded attempts, lost last attempt, failing last attempt) expect ESCALATED and a BLOCKED workflow;
  - the policy-failure test expects ESCALATED;
  - the Step 4.4 test's engine stand-in now runs the real verification and evaluation;
  - the replan tests complete task A through a real attempt and verification instead of SQL;
  - the Step 1.7 lifecycle tests, which walk statuses by hand, now record the successful attempt and both verifiers' PASSED results before the final step, as the platform would store them.
- **Frontend:** none needed; escalated tasks already offer "Assign agent".

## Checks last executed (Step 5.5)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (188 files), alembic check;
  - pytest **1098 passed**: 1095 plus 3 new integration tests (the engine and trigger refusing an unverified completion, the deadline pause once, the escalated reassignment's attempt number), plus the updated escalation tests;
  - frontend: eslint, typecheck, Vitest **115**, Playwright **15 passed**, build.
- **An earlier gate run failed** on the Step 1.7 lifecycle tests, whose hand-walked completions the new guards rightly refused. Their setup now records the accepted attempt.

  A first version of the attempt-count fix also broke the existing retry test (a rework retry with no recorded attempt). The rule now takes the larger of the counted and recorded attempts.
- **Deliberate-bug check** (restored byte-for-byte): skipping the engine's acceptance check fails the acceptance test. The trigger then refuses at the database instead, which the test distinguishes.
- **Environment:**
  - Docker Desktop stopped once and was restarted;
  - the dev DB is at `0023`;
  - no servers were left running after E2E.

## Step 5.4 — replanning (ADR-0033; resolves OD-16)
- **Owner decisions (2026-11-15):**
  - paused or blocked workflows only, with nothing in flight; completed tasks kept, unfinished replaced;
  - the model drafts, people confirm;
  - the platform only suggests;
  - confirming follows the autonomy policy.
- **Request:** `POST …/replan` (Member; PAUSED/BLOCKED, analysis READY, no draft pending; else 409 `REPLAN_NOT_ALLOWED`).
- **The plan job** (`app/planning/plan.py`) drafts a replan when the workflow is PAUSED or BLOCKED:
  - `replan_basis` keys the completed tasks `done-N`, and the prompt `replan/v1` gets `<completed_tasks>` and `<unfinished_tasks>` as delimited data (titles, criteria, statuses);
  - planned tasks gain `depends_on_completed`, and unknown keys are retried as invalid output;
  - drafts store `kind` and `basis` (migration `0022`, with checks that a replan always has a basis);
  - the mock replan redoes each unfinished task on top of all completed ones.
- **Validation:** `analyse_plan(..., completed_keys=...)` reports `UNKNOWN_COMPLETED_TASK` (an error), at preview and at confirmation.
- **Confirmation** (`tasks._confirm_replan`) refuses:
  - workflows not PAUSED/BLOCKED (409);
  - non-admins on approval-required workflows (403);
  - in-flight tasks (409 `TASKS_IN_FLIGHT`);
  - stale bases (409 `PLAN_DRAFT_STALE`).

  It removes unfinished tasks as history (already CANCELLED ones are only marked removed), keeps COMPLETED and FAILED tasks, creates the new tasks with edges to completed ones, records `PLAN_CONFIRMED` (`kind`, created/removed/kept), and never resumes.
- **Orchestration v4:** a BLOCKED workflow gets `unblock` (the blocking required tasks, suggesting reassign, retry or replan); PAUSED mentions replanning. The generic `blocked` step now applies only to running workflows that cannot progress.
- **Frontend:**
  - "Replan remaining work" on paused or blocked workflows;
  - replan drafts badged, listing the kept completed work, with "Builds on completed" per task;
  - a replan confirm dialog (no replace/add choice), offered only to those allowed to confirm.
- **Found by the first gate run:** SQLAlchemy stores Python `None` in a JSONB column as JSON `null`, not SQL NULL, so every plain plan draft violated the new `replan_has_basis` check (15 plan-generation tests failed). `workflow_plans.basis` now uses `JSONB(none_as_null=True)`, as does `verification_results.findings` (Step 5.2) for consistency; this is Python-side only, with no migration.
- **Found by the second gate run:** the real-worker diamond test (Step 4.6) failed its overlap check. Since Step 5.2, its slow test adapter (1 s per call) also served the semantic evaluator, so evaluations held the worker's 2 threads. The evaluator now gets a fast mock gateway and the worker 3 threads; the overlap assertion is unchanged, and the test passed 3 runs in a row.
- **Found on the way:** removed tasks must be CANCELLED (a check constraint), so an optional FAILED task cannot be removed. Failed tasks now stay as final history while their work is replanned; the API test covers it.
- **Tests changed (intended behaviour changes):**
  - the graph version pins moved to v4;
  - the generic blocked-step test now assesses a RUNNING workflow, since BLOCKED workflows get `unblock`.

## Checks (Step 5.4)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0, on the third run:**
  - backend: ruff format, ruff check, mypy (187 files), alembic check;
  - pytest **1095 passed** (1084 plus 11 new):
    - 6 unit tests: schema, DAG checks against the basis, basis building, delimited prompt, mock replan, retries on unknown references;
    - 4 API tests: full replan of a blocked workflow (OD-16) with resume, refusals while running or in flight, admin confirmation for approval workflows, stale basis;
    - 1 graph test: `unblock`;
  - frontend: eslint, typecheck, Vitest **115** (3 new: replan preview, replan confirm, request and role), Playwright **15 passed**, build.
- **Earlier runs failed:**
  - the first, on the JSON-null bug;
  - the second, on the real-worker diamond's thread starvation.

  Both are fixed and described above.
- **Deliberate-bug check** (restored byte-for-byte): an empty in-flight set fails the in-flight refusal test.
- **Environment:** the dev DB is at `0022`; no servers were left running after E2E.

## Step 5.3 — rework, retries and reassignment (ADR-0032)
- **Owner decisions (2026-11-15):**
  - automatic bounded retries;
  - the platform reassigns once (amends ADR-0023);
  - everything is retried except policy failures;
  - instructions are platform text only.
- **Policy (`app/verification/rework.py`, `retry/v1`):** `schedule_rework` runs in the failure's transaction (runner, deterministic checks, semantic evaluation, recovery). It:
  - waits for people on `NOT_RETRIED` codes (TOOL_PERMISSION_DENIED, TOOL_CALL_LIMIT_EXCEEDED, AGENT_RUNTIME_UNAVAILABLE, OUTPUT_SCHEMA_INVALID, OUTPUT_SCHEMA_UNUSABLE);
  - reassigns once after two agent failures (not WORKER_LOST) by the current agent, when another eligible agent exists. It stores an `agent_selections` row with `decided_by_user_id` NULL and writes `TASK_REASSIGNED` (SCHEDULER);
  - otherwise retries the same version (`TASK_ASSIGNED`, `automatic_retry`, `policy`);
  - always increments `attempt_count`.
- **Instructions:**
  - `instructions_for` maps the previous attempt's error code and verification errors to fixed sentences (criteria by id, deliverables by position, max 20);
  - the runner computes them at claim and stores them in `agent_executions.rework_instructions` (migration `0021`);
  - they go on the contract (`contract_version` 2) and, for model agents, in a platform message after the delimited contract.
- **Worker grants:** `agent_selections` SELECT and INSERT (re-provisioned).
- **API and UI:** `rework_instructions` on each attempt; "Corrective instructions given" in the attempts panel.
- **Recovery:** a lost worker now goes through `schedule_rework` (same behaviour: same agent, never a reassignment).
- **Found on the way:** the selection rules count only agents with a runtime as eligible, so the reassignment tests give their agents the built-in General runtime reference. They use a skill pair no built-in agent has, so the outcome doesn't depend on test order.
- **Tests changed (intended behaviour changes):**
  - the bounded-attempts test no longer retries by hand;
  - the two verification-failure tests now expect the automatic retry (the VERIFICATION_FAILED event is second to last);
  - the verification test world can create several agents with given skills.
- **Follow-up:** the selection rules' history factor is still `not_scored`; scoring it from verification outcomes needs a new rules version.

## Checks (Step 5.3)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (185 files), alembic check;
  - pytest **1084 passed** (1074 plus 10 new):
    - 5 unit tests: instruction mapping, transient failures, cap, policy codes, the platform message after the contract;
    - 5 integration tests: retried with instructions, reassigned once, same agent when no other is eligible, and policy failures waiting for people (2 cases);
  - frontend: eslint, typecheck, Vitest **112** (1 new: corrective instructions), Playwright **15 passed**, build.
- **Deliberate-bug check** (restored byte-for-byte): `MAX_REASSIGNMENTS = 0` fails the reassignment test.
- **Environment:**
  - Docker Desktop had stopped and was restarted;
  - the dev DB is at `0021`, and roles were re-provisioned;
  - no servers were left running after E2E.

## Step 5.2 — semantic evaluation (ADR-0031)
- **Owner decisions (2026-11-15):**
  - every passing submission is evaluated;
  - not met or a conflict fails, partly met, incomplete and unstated assumptions are warnings;
  - retry, then escalate without counting against the agent.
- **Flow:**
  - passing deterministic checks now request `task.evaluate`, and the task stays VERIFYING;
  - `app/verification/semantic.py` (Celery `agentflow.evaluate_task`, 300/330 s limits) runs claim → up to 3 model calls (`semantic_evaluation` purpose, recorded in `llm_usage` against the attempt) → finish under the workflow lock: COMPLETED, REWORK_REQUIRED/FAILED, or ESCALATED (`EVALUATION_UNAVAILABLE`).
- **Evaluator `semantic/v1`:**
  - the strict `Evaluation` model: an objective verdict and reason; per-criterion verdict, evidence and reason; complete, consistent, assumptions_explicit and conflicts_with_requirements; a summary;
  - findings must cover each criterion once, or the reply is retried with issue codes;
  - contract and submission are delimited (every `</` escaped), with no platform ids;
  - a mock default finds everything met.
- **Decision (`decide`):**
  - errors: OBJECTIVE_NOT_MET, CRITERION_JUDGED_NOT_MET, CONFLICTS_WITH_REQUIREMENTS;
  - warnings: OBJECTIVE_PARTIAL, CRITERION_JUDGED_PARTIAL, INCOMPLETE, INCONSISTENT, ASSUMPTIONS_NOT_EXPLICIT.
- **Migration `0020`:** `verification_results.findings` (JSONB, NULL for checks); the findings are untrusted model text, shown as plain text only.
- **Recovery:** interrupted evaluations (claimed more than 450 s ago, still pending) are escalated with `EVALUATION_INTERRUPTED`; lost `task.evaluate` messages are resent (`reevaluated`, `interrupted_evaluations`).
- **State machine fix found by a test:** VERIFYING now lasts through a model call, but had no edge to CANCELLED. A person couldn't cancel such a task, and cancelling its workflow failed. VERIFYING → CANCELLED (people or system) was added, and the state machine test's VERIFYING exemption removed (stricter).
- **Frontend:** one section per verifier ("Platform verification: deterministic checks" / "…: semantic evaluation"); the evaluator's objective and per-criterion findings shown as plain text; issue labels for the new codes.
- **Tests changed (intended behaviour changes):**
  - the deterministic pass now leaves the task VERIFYING (the 5.1 pass test now runs the evaluation too);
  - the scenario helper also runs the evaluation;
  - real-worker tests patch the worker module's gateway, and the single-task one filters `llm_usage` by purpose;
  - the API test expects both results;
  - E2E journey 9 names both verification sections.

## Checks (Step 5.2)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (182 files), alembic check;
  - pytest **1074 passed** (1056 plus 18 new: 12 unit tests of the evaluator's rules, prompt, mock and bounded attempts; 6 integration tests of not met → rework, warnings passing, escalation, duplicate and stale requests, cancellation during evaluation, and recovery);
  - frontend: eslint, typecheck, Vitest **111** (1 new: evaluator findings), Playwright **15 passed**, build.
- **Deliberate-bug check** (restored byte-for-byte): making the evaluator's "criterion not met" only a warning fails one unit test and one integration test.
- **Environment:** the dev DB is at `0020`; no servers were left running after E2E.

## Step 5.1 — deterministic verification (ADR-0030)
- **Owner decisions (2026-11-15):**
  - failures go to rework and people retry; a failure on the third attempt fails the task;
  - NOT_MET fails, PARTIAL is a warning;
  - `jsonschema` is a direct dependency;
  - results show in the attempts panel.
- **Dependency:** `jsonschema` 4.26.0 is now direct. It was already locked through LiteLLM, so nothing new was downloaded; it is added to the existing mypy `ignore_missing_imports` override, as for Celery.
- **Flow:**
  - the engine writes `task.verify` whenever a task reaches SUBMITTED;
  - `app/verification/job.py` (Celery `agentflow.verify_task`, execution queue) runs as one transaction: inbox, workflow lock, still SUBMITTED, checks on the latest successful attempt, a stored result, then VERIFYING → COMPLETED / REWORK_REQUIRED / FAILED (VERIFIER).
- **Checks (`deterministic/v1`):** submission, criteria_coverage, criteria_claims, deliverables, output_schema (capped at 20 mismatches, remote `$ref` never fetched), runtime_outputs (Developer/QA), platform_note. Issues are codes, severities and task-data locations only.
- **Migration `0019`:** `verification_results` (append-only trigger, RLS tenant and platform policies, unique `execution_id` + `verifier`); worker grants SELECT and INSERT.
- **API:** `GET …/tasks/{task_id}/verification`, and `verifications` on each attempt in `…/executions`.
- **Recovery:** the sweep also resends `task.verify` messages published 15 minutes ago and never consumed (`reverified`).
- **Orchestration:** `orchestration/v3`; the awaiting-verification summary no longer says "arrives in Phase 5".
- **Frontend:**
  - a Platform verification section per attempt: Passed or Failed, the verifier, and each issue in plain words with its criterion, deliverable or schema location;
  - a polling fix: the workflow page used to stop polling before the post-completion reassessment arrived, leaving a stale Next-step banner. `isLive` now keeps polling for up to the five existing reassessment checks.
- **Tests changed (intended behaviour changes):**
  - the scenario tests' verification helper now runs the real verification job;
  - both real-worker tests now wait for COMPLETED, since the worker also verifies;
  - the RLS and fresh-schema table lists include `verification_results`;
  - the graph version pins moved to v3, and the awaiting-verification summary test asserts the new text exactly;
  - E2E journey 9 now ends Completed, with the banner gone and the verification shown; journey 12 now runs the dependent task too (its timeout is raised to 240 s, and it took 50 s).

## Checks (Step 5.1)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (179 files), alembic check;
  - pytest **1056 passed** (1026 plus 30 new: 21 unit tests of the checks, 9 integration tests of the job, recovery and grants; plus the API assertions added to the execution-history tests);
  - frontend: eslint, typecheck, Vitest **110** (3 new: two for the verification section, one for polling after completion), Playwright **15 passed**, build.
- **Deliberate-bug check** (restored byte-for-byte): downgrading the agent's NOT_MET claim to a warning fails one unit test and two integration tests (rework, and failing the last attempt).
- **Found on the way:**
  - the first E2E run of journey 12 failed on a stale Next-step banner. The worker log showed the post-completion assessment was stored after the page had stopped polling: a Step 4.1 polling gap, fixed by `isLive`;
  - a test variable named `secret` tripped the secret scan; it was renamed `agent_text`. That file's ruff, mypy and tests were rerun after the gate.
- **Environment:** the dev DB is at `0019`, and roles were re-provisioned; no servers were left running after E2E.

## Step 4.6 — parallel and sequential execution tests
- **Owner decisions (2026-11-15):**
  - also run a graph through a real two-thread Celery worker;
  - seeded random graphs with fixed seeds;
  - an E2E journey for the parallel half;
  - write `docs/TESTING.md`.
- **`backend/tests/integration/test_execution_scenarios.py`:** workflows with pre-assigned tasks, driven to completion with a verification stand-in:
  - a chain, a diamond, a fan-out wider than the limit by priority, a resume with ready and waiting tasks, and five simultaneous claims against a limit of 2;
  - 20 seeded random graphs with invariant checks at every claim;
  - a diamond through a real Celery worker (threads pool, concurrency 2, Redis DB 13), checking that B's and C's attempts overlap and that A and D are ordered.
- **Bug found and fixed (`app/workflows/engine.py`, ADR-0028 amended):** when several pre-assigned tasks became ready in one transaction, each was dispatched as it became ASSIGNED, so creation order beat priority and extra dispatches were written. The engine now:
  - assigns the newly ready tasks first, then decides once (`transition_task(..., dispatch=False)`);
  - reconciles before dispatching on resume;
  - counts tasks already dispatched in the transaction as taking a slot.
- **Test isolation fix:** a second real-worker test in one pytest process published through the first test's cached Celery broker pools (a different Redis database), so its worker never received the messages. Both real-worker tests now reset `celery_app._pool` and `celery_app.amqp._producer_pool` with `monkeypatch`, and pass in either order.
- **E2E journey 12:** three pre-assigned tasks; after the start, the two independent ones reach Submitted by themselves, and the dependent one stays Pending (the banner reads "2 tasks submitted and awaiting verification"). With the E2E stack's single solo worker, they run one after the other; the overlap is shown by the threaded real-worker test.
- **Docs:** `docs/TESTING.md` (suites, how to run them, rules for new tests, the execution scenario matrix, known Windows noise); linked from the README and CLAUDE.md.
- **No ADR of its own:** the step adds tests and fixes a bug against ADR-0028's decisions, so ADR-0028 is amended instead.

## Checks (Step 4.6)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (172 files), alembic check;
  - pytest **1026 passed** (1000 plus 26 new scenario tests: 6 named scenarios, 20 seeded random graphs and the real-worker diamond);
  - frontend: eslint, typecheck, Vitest **107**, Playwright **15 passed** (journey 12 added), build.
- **An earlier gate run failed** on the real-worker diamond, which timed out. That led to the test isolation fix above: the failure reproduced deterministically whenever two real-worker tests ran in one process, and both orders pass after the fix.
- **Deliberate-bug check** (restored byte-for-byte): putting back the per-task dispatch in `reconcile_workflow` (`dispatch=True`) fails the resume test.
  - The fan-out test passed under that mutation: with the bug, its outcome depends on the order of random task ids (tasks created in one transaction share a timestamp), so it catches the regression only sometimes. The resume test catches it every time.
- **Environment:**
  - Docker Desktop had stopped at the start of the session and was restarted;
  - the dev DB is still at `0018`; no servers were left running after E2E.

## Step 4.5 — cancellation and restart recovery (ADR-0029)
- **Owner decisions (2026-11-14):**
  - lost attempts retry automatically, bounded by the three attempts;
  - a time-based sweep detects lost workers;
  - cancelled agents stop at their next model or tool call;
  - the sweep also resends lost dispatches and fails interrupted planning jobs.
- **Cooperative cancellation (`app/execution/runner.py`):**
  - `AttemptGuard` runs `is_current` before every model call (`_GuardedModels`) and tool call (`ToolGateway(before_call=...)`); a stopped call writes no usage or invocation row;
  - `AttemptCancelledError` is raised even if the agent caught it, ahead of tool violations;
  - `attempt_is_current`: execution RUNNING and task IN_PROGRESS, so pausing keeps attempts running; database errors let the attempt go on;
  - `AgentContext.models` is now the `ModelCaller` protocol (`app/llm/gateway.py`).
- **Recovery sweep (`app/execution/recovery.py`, Beat `agentflow.recover` every 60 s, maintenance queue):**
  - lost attempts (RUNNING more than 660 s + 120 s): `WORKER_LOST`, then REWORK_REQUIRED → ASSIGNED (SCHEDULER, `automatic_retry`) with `attempt_count + 1`, or FAILED after the third attempt; a cancelled task's lost attempt becomes CANCELLED;
  - lost dispatches: the latest dispatch of an ASSIGNED task in a RUNNING workflow, published over 15 min ago and never claimed, is resent within free slots;
  - interrupted planning jobs: a PENDING analysis/plan request claimed over 450 s ago is failed through `analysis.record_failure` / `plan.record_failure` (`*_INTERRUPTED`).
- **Migration `0018`:** partial index `ix_agent_executions_running_started_at`. No new tables or grants.
- **Refactors:** the planning time limits moved to `analysis.JOB_*_TIME_LIMIT_SECONDS` and the hard agent limit to `runner.AGENT_HARD_TIME_LIMIT_SECONDS` (values unchanged).
- **Frontend:** no change; attempt error codes and event reasons already show as text.
- **Tests changed:** run_agent calls whose agents reach models or tools now pass `is_current` (unit: always current; integration: the real check against the test database), because the default check reads the worker database; the Celery route test includes `agentflow.recover`.

## Checks (Step 4.5)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format, ruff check, mypy (171 files), alembic check;
  - pytest **1000 passed** (988 plus 12 new):
    - 9 integration tests: a lost worker's task retried and completed; a lost last attempt failing the task; a cancelled task's lost attempt closed as cancelled; a running agent stopped at its next call after cancellation; pausing keeps an attempt current; a lost dispatch resent once; a claimed or deferred dispatch never resent; interrupted analysis and plan requests failed;
    - 2 unit tests: no model call after cancellation; the guard stays stopped when the agent swallows the error;
    - 1 unit test: recovery thresholds above the worker time limits;
  - frontend: eslint, typecheck, Vitest **107**, Playwright **14 passed**, build.
- **Deliberate-bug checks** (both restored byte-for-byte):
  - making `attempt_is_current` ignore the task status fails both cancellation tests;
  - dropping the retry's `attempt_count` increment fails the lost-worker test.
- **Environment:** the dev DB is at `0018`, and roles were re-provisioned; no servers were left running after E2E.

## Step 4.4 — dependency-aware scheduling (ADR-0028)
- **Owner decisions (2026-11-14):**
  - pre-assignment of PENDING tasks is allowed; they run when ready;
  - per-workflow limit only (`max_parallel_tasks`), no workspace-wide cap.
- **Engine (`app/workflows/engine.py`):**
  - `_dispatch_waiting` dispatches only as many ASSIGNED tasks as there are free slots, in `dispatch_order` (priority desc, then `created_at`, then id), once per task per transaction (`_transaction_marker`, shared with `request_orchestration`);
  - it runs after a task becomes ASSIGNED, after a task leaves a slot, and on resume; assigning no longer writes a dispatch directly;
  - `reconcile_workflow` moves a pre-assigned task READY → ASSIGNED as SCHEDULER (`pre_assigned: true`).
- **Service (`app/services/tasks.py`):** assigning a PENDING task pins the version and records `TASK_ASSIGNED`/`TASK_REASSIGNED` with `pre_assigned: true`, without a status change (refused in terminal workflows); changing `required_skills` clears the pin (`pre_assignment_cleared`).
- **Orchestration:** `orchestration/v2` reports ASSIGNED tasks as waiting for a free slot.
- **Frontend:** "Pre-assign agent…" in the menu of PENDING tasks in non-terminal workflows, opening the assignment dialog.
- **Tests changed (intended behaviour changes):**
  - the parallel-limit test no longer expects a dispatch for a task assigned while the slot is busy (it now writes one manually to show the claim still defers);
  - the API test that expected 409 when assigning a PENDING task now expects a pre-assignment (200, PENDING, no dispatch);
  - the graph version pins moved to v2, and a PLANNING PENDING task's menu now includes "preassign".

## Checks (Step 4.4)
- **Full gate (`check.ps1 -E2E`):**
  - backend ✔: ruff format (169 files), ruff check, mypy (169 files), alembic check;
  - pytest **988 passed** (982 plus 6 new: 2 unit graph cases for tasks waiting for a slot, 3 integration scheduling tests for concurrency in priority order, freed slots by priority and pre-assigned tasks dispatched when ready, and 1 API test for clearing a pre-assignment on a skills change);
  - frontend: lint ✔ and typecheck ✔. The gate's Vitest stage then failed on one 5-second timeout in an untouched file (`permission-review.test.tsx`) while the machine was busy (CPU about 80%: browser and editor). In the runs before it, other untouched UI tests had timed out the same way, and they passed when run alone (16/16);
  - so the remaining frontend stages were rerun in the gate's order with the gate's commands: Vitest **107 passed**, Playwright **14 passed**, build ✔. No test timeouts were changed.
- **Deliberate-bug check** (restored byte-for-byte): reversing `dispatch_order` (lowest priority first) makes both priority tests fail.
- **Environment:** the dev DB is still at `0017` (no migration in this step); no servers were left running after E2E.

## Step 4.3 — outbox hardening, failed jobs and worker health (ADR-0027)
- **Owner decisions (2026-11-14):**
  - failed jobs on the workflow page, with admin retry;
  - stranded executions (OD-17) moved to Step 4.5;
  - readiness reports the relay heartbeat and backlog.
- **Permanent failures:** `outbox.PermanentPublishError` for no route, or a payload missing the ids in `REQUIRED_PAYLOAD`; the relay marks such events FAILED after one attempt (`mark_failed(permanent=True)`).
- **Failed jobs (resolves OD-18):**
  - `app/services/background_jobs.py`;
  - `GET …/workflows/{id}/failed-jobs` (Viewer), `GET /workspaces/{id}/failed-jobs` (ADMIN, paginated), `POST …/failed-jobs/{event_id}/retry` (ADMIN, workflow lock);
  - a retry resets the event to PENDING with 0 attempts and writes `BACKGROUND_JOB_RETRIED` (migration `0017`). Responses expose `error_type` only, never `last_error`.
- **Heartbeat:**
  - the relay task writes `agentflow:workers:relay_heartbeat` (run time and oldest due-pending age, TTL 300 s) to the app Redis database after each run; failures are logged, never fatal;
  - `/health/ready` adds `workers`: ok / unavailable (silent > 60 s) / lagging (backlog > 300 s).
- **Frontend:** a "N background jobs failed" section on the workflow page (purpose, task, attempts, error type, time), with Retry for admins.
- **Tests changed:**
  - the readiness tests now write a relay heartbeat (the unit test expects `workers: unavailable` without Redis);
  - the unknown-route test now expects the more specific `PermanentPublishError`, and a missing-payload test was added.

## Checks (Step 4.3)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (169 files), ruff check, mypy (169 files), alembic check;
  - pytest **982 passed** (965 plus 17 new: 9 unit heartbeat/error-type tests, 1 unit missing-payload test, 7 integration tests for failed-job visibility, retry and audit, workspace scoping, permanent publish failures and heartbeat recording, plus 2 readiness cases);
  - frontend: eslint, typecheck, Vitest **107** (3 new: failed-jobs section), Playwright **14 passed** (the stack's readiness wait now includes the relay heartbeat), build.
- **Deliberate-bug check** (reverted): making the relay retry permanent failures makes both permanent-failure tests fail (the events stay PENDING).
  - A first attempt at this check is void: Docker had stopped (machine restart), so both tests errored at setup with connection timeouts. Docker Desktop was restarted and the check rerun.
- **Environment:**
  - the dev DB is at `0017`; no servers were left running after E2E;
  - in this session the Git Bash shell lacked coreutils (`cp`, `grep`), so PowerShell was used for those steps.

## Step 4.2 — orchestration checkpoints (ADR-0026)
- **Owner decisions (2026-11-14):**
  - the library checkpointer on our own tables;
  - the latest 20 checkpoints per workflow.
- **New dependency:** `langgraph-checkpoint-postgres` 3.2.1 (plus `psycopg-pool` 3.3.3).
- **Migration `0016_orchestration_checkpoints`:**
  - the library's four tables with its columns and keys, our index names, and its 10 migrations recorded as applied (`setup()` is never called, and is a tested no-op);
  - RLS enabled and forced with only the platform policy.
  - Models mirror the tables, so `alembic check` covers them; a unit test pins the library's migration count and columns.
- **Access:** the API is excluded from all four tables. The worker gets SELECT/INSERT/UPDATE/DELETE on the data tables and nothing on `checkpoint_migrations`.
- **Job:**
  - a `PostgresSaver` on the job session's psycopg connection, so checkpoints commit with the assessment under the workflow lock;
  - thread = workflow id; `next_step.checkpoint_id` is recorded.
  - `assess()` returns `(step, checkpoint_id)`.
- **Retention (hourly cleanup):** `checkpoints` (beyond 20 per thread, or workflow gone), `checkpoint_writes` (checkpoint gone), `checkpoint_blobs` (no longer referenced).

## Checks (Step 4.2)
- **Full gate (`check.ps1 -E2E`) ✔ on the second run, exit 0:**
  - backend: ruff format (164 files), ruff check, mypy (164 files), alembic check;
  - pytest **965 passed** (961 plus 4 new: 2 unit pin tests for library migrations and columns, 2 integration tests for per-workflow checkpointing with no API access, no prompt text and a no-op `setup()`, and retention keeping the newest 20 and dropping orphans);
  - frontend: eslint, typecheck, Vitest **104**, Playwright **14 passed**, build.
- **First gate run failed:** `test_every_table_is_workspace_scoped_or_explicitly_exempt` correctly flagged the four checkpoint tables. They were added to its exemption list, each with its reason (library schema, worker-only, platform-only RLS, keyed by workflow id).
- **Deliberate-bug check** (reverted): making retention keep the oldest checkpoints makes the retention test fail.
- **Environment:** the dev DB is at `0016`, and both roles were re-provisioned; no servers were left running after E2E.

## Step 4.1 — LangGraph orchestration graph (ADR-0025)
- **Owner decisions (2026-11-14):**
  - assess and report only, with no new automatic work;
  - a workflow page banner.
- **New dependency:** `langgraph` 1.2.22 (handoff §3), locked in `uv.lock`. It brings `langchain-core`, `langgraph-checkpoint`/`-prebuilt`/`-sdk` and `langsmith`; LangSmith tracing is disabled via `langsmith.configure(enabled=False)`.
- **`app/orchestration/graph.py` (`orchestration/v1`):**
  - state: workflow status and task snapshot (identifiers and statuses only), counts, `next_step`;
  - nodes: `count_tasks`, a conditional `route`, and terminal nodes (`finished`, `workflow_step`, `assign_agents`, `running`, `awaiting_verification`, `blocked`) returning `{kind, actor, summary, task_ids}`.
- **Trigger and job:**
  - `engine.request_orchestration` writes one `workflow.orchestrate` outbox row per status-changing transaction (deduplicated by a per-transaction marker);
  - `app/orchestration/job.py` (Celery `agentflow.orchestrate_workflow`): inbox deduplication, workflow lock, snapshot, graph, then stores `workflows.next_step` without bumping `revision`.
- **Migration `0015_orchestration_next_step`:** `workflows.next_step` JSONB. `WorkflowResponse.next_step` is null until the first assessment.
- **Frontend:**
  - a "Next step" banner (title by actor, summary, assessed time);
  - after new events, up to five extra polls refresh the workflow while its assessment is older than the latest event.
- **Tests changed:** the relay and dispatch tests remove orchestration requests in their setup, as they did for analysis requests. The real-worker test selects the dispatch event by type.
- **Bug found by a new test and fixed:** tasks awaiting rework keep their previous assignment, and were first counted but left out of the listed task IDs. Counting and listing now share one rule.

## Checks (Step 4.1)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (161 files), ruff check, mypy (161 files), alembic check;
  - pytest **961 passed** (941 plus 20 new: 17 unit graph tests including the LangSmith-off check, and 3 integration tests: one request per transaction, stored without a revision bump, redelivery, any delivery order, a foreign-workspace delivery);
  - frontend: eslint, typecheck, Vitest **104** (4 new: banner and stale-assessment check), Playwright **14 passed** (journey 8/9 now waits for the banner to say "awaiting verification"), build.
- **Warnings.** pytest's 12 warnings are the known LiteLLM-internal pydantic notices.
- **API imports:** the API process loads neither LangGraph, LangSmith, the graph nor LiteLLM (checked).
- **Deliberate-bug check** (reverted): removing the per-transaction deduplication makes the delivery-order test fail (more than one request per transaction).
- **Environment:** the dev DB is at `0015`, and both roles were re-provisioned; no servers were left running after E2E.

## Step 3.7 — platform agent proposals (ADR-0024)
- **Owner decisions (2026-11-14):**
  - proposals are filed automatically when a draft is confirmed;
  - a safe template, with no model;
  - a per-tool permission review.
- **The gap:** the built-ins cover every single skill, so the gap is a task whose skill **set** no single active agent covers (no eligible ADR-0023 candidate).
- **Trigger:**
  - `confirm_plan_draft` checks each distinct new skill set when the workflow allows proposals, and `agents.propose_specialists` files PENDING proposals;
  - it skips skill sets already pending and specialists that already exist by name;
  - audit with no actor and `source: platform`; `PLAN_CONFIRMED.agent_proposals_created`.
- **Template:** `Specialist: <skills>`, category `custom`, exactly the task's skills, `builtin://general/v1`, no tools, default model and limits, and a rationale naming the task. `requested_by` is NULL. Approval is unchanged (ADMIN, not the author; INACTIVE agent).
- **Migration `0014_platform_agent_proposals`:** `source_workflow_id`/`source_task_id` with composite workspace keys, a task-needs-workflow check, and the freeze trigger extended to the links (CREATE OR REPLACE; downgrade restores the 0003 version).
- **API and frontend:**
  - the proposal response has its source links, and the catalog tools have `usable_now`;
  - the Proposals page shows "by the platform" with a source-workflow link, and a **Permission review** (risk, usable now or permission only, owner needed for HIGH, or "Requests no tools").

## Checks (Step 3.7)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (155 files), ruff check, mypy (155 files), alembic check;
  - pytest **941 passed** (938 plus 3 new integration tests: one proposal per uncovered skill set with dedupe and INACTIVE approval; none without the setting; frozen source links). The catalog test now also checks `usable_now`;
  - frontend: eslint, typecheck, Vitest **100** (2 new: permission review), Playwright **14 passed**, build.
- **Migration round trip:** `0014` downgraded and re-applied cleanly on the dev DB before the gate.
- **Deliberate-bug check** (reverted): ignoring the workflow's "Allow agent proposals" setting makes the no-proposals test fail.
- **Environment:** the dev DB is at `0014`, and both roles were re-provisioned; no servers were left running after E2E.

## Step 3.6 — rule-based agent selection (ADR-0023)
- **Owner decisions (2026-11-14):**
  - the platform suggests and people assign;
  - no history scoring until verification;
  - a new append-only table;
  - the Assign dialog ranks agents with reasons.
- **`app/agents/selection.py` (`selection/v1`, pure):**
  - hard filters: skills and runtime;
  - scored: `skill_fit` (40, specialists first), `tool_fit` (20, usable grants), `workload` (30 / (1 + in-flight));
  - not scored: `history`, `cost`, `latency` and `policy`, each with its reason;
  - order: eligible by score, then name, then id; excluded last.
  - Runnable references come from the instruction registry, so the API never loads the model gateway.
- **Service and API:**
  - `selection.rank_for_task` / `record_selection`;
  - `assign_agent` stores a server-computed `agent_selections` row and adds `selection_id`/`selection_rank` to the event;
  - `GET …/agent-suggestions` and `GET …/agent-selections` (Viewer).
- **Migration `0013_agent_selections`:** composite foreign keys, a `RESTRICT` user reference, rank/eligibility checks, an append-only trigger, and RLS tenant and platform policies (no worker grant).
- **Frontend:** the Assign dialog now uses the suggestions: suitable agents best first with a "Suggested" badge, score and reasons, plus a separate "Not suitable" list with the failed rules.

## Checks (Step 3.6)
- **Full gate (`check.ps1 -E2E`) ✔ on the second run, exit 0:**
  - backend: ruff format (154 files), ruff check, mypy (154 files), alembic check;
  - pytest **938 passed** (929 plus 9 new: 6 unit ranking tests, 3 API tests for suggestions, the stored rationale with the append-only check, and workspace scoping);
  - frontend: eslint, typecheck, Vitest **98** (2 new: dialog ranking and free choice), Playwright **14 passed**, build.
- **First gate run failed in E2E.** Journey 8/9 hit a revision conflict on "Submit plan for approval":
  - **Cause:** the API log showed the task was created and the workflow refetched, but the page re-rendered late under load, so the click sent the old revision. The server refused it correctly.
  - **Fix:** the journey's inline task-adding steps (since Step 3.1) now wait for the new task's heading, as the shared `addTask` helper does. No assertion was removed.
- **Deliberate-bug check** (reverted): inverting the ranking order makes 2 ranking tests fail.
- **Environment:** the dev DB is at `0013`, and both roles were re-provisioned; no servers were left running after E2E.
- **Also fixed:** a SQLAlchemy 2.1 deprecation (`Result.tuples()`) in the new workload query.

## Step 3.5 — Developer and QA agents (ADR-0022)
- **Owner decisions (2026-11-14):**
  - the Developer delivers structured, path-checked file proposals;
  - QA designs and reviews tests only.
- **Runtimes:**
  - `DeveloperAgent` (`builtin://developer/v1`, `agent_development`) and `QAAgent` (`builtin://qa/v1`, `agent_qa`);
  - no shell, process, file or network access, only the model gateway;
  - the instructions forbid claiming execution, passing tests or written files.
- **Generic mechanisms on `ModelAgent`:**
  - `outputs_model`, sent as a second schema and checked, with `OUTPUTS_INVALID` / `TEST_CASE_UNKNOWN_CRITERION` triggering the corrective retry;
  - `platform_note` plus `note_unless_tools`; Research now uses the same mechanism.
- **`app/agents/outputs.py`:**
  - `ProposedFile` with path checks: relative POSIX, no traversal or absolute paths, drives, backslashes, `:` or spaces, at most 12 segments, no VCS/credential folders, no `.env*` except `.env.example`;
  - `DeveloperOutputs` and `QAOutputs` (test cases covering contract criteria).
- **Frontend:** the executions panel shows proposed files and tests (collapsible, `<pre>`) and designed test cases, as plain text, marked not applied or run.
- **Tests changed:** two Step 3.4 tests that listed Developer and QA as having no runtime now expect their runtimes. Unknown and custom references still fail.

## Checks (Step 3.5)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (149 files), ruff check, mypy (149 files), alembic check;
  - pytest **929 passed** (900 plus 29 new: path, output and runtime tests for Developer and QA);
  - frontend: eslint, typecheck, Vitest **96** (2 new: proposed files and test cases rendered as plain text), Playwright **14 passed**, build.
- **Warnings.** pytest's 12 warnings are the known LiteLLM-internal pydantic notices.
- **Deliberate-bug check** (reverted): allowing `..` path segments makes 3 tests fail (2 path tests, 1 corrective-retry test).
- **Environment:** the dev DB stays at `0012` (no migration); no live model call was made; no servers were left running.

## Step 3.4 — built-in agent runtimes (ADR-0021)
- **Owner decisions (2026-11-14):**
  - versions without a runtime fail the attempt (`AGENT_RUNTIME_UNAVAILABLE`);
  - one corrective retry on invalid output;
  - Research works from model knowledge only.
- **`app/agents/instructions.py`:** immutable texts for `builtin://researcher|analyst|writer|general/v1`, plus common rules (contract is delimited data, never invent sources or results, one claim per criterion, verification is independent).
- **`app/agents/specialists.py`:**
  - `ModelAgent` makes one structured gateway call per try (version profile, temperature, output tokens capped by the token budget);
  - one corrective retry naming only issue codes;
  - `ResearchAgent` always appends a platform note about missing retrieval tools;
  - `RUNTIMES` / `runtime_for`;
  - deterministic mock defaults per purpose (`agent_research`, `agent_analysis`, `agent_writing`, `agent_general`).
- **Prompt:** instruction, rules, criterion ids and schema in the system message; the contract JSON inside `<task_contract>` (with `</` escaped and no platform IDs).
- **Runner and worker:**
  - `run_agent` chooses the runtime from the version's instruction reference;
  - `AgentContext.models` is the gateway;
  - the worker maps `AgentRuntimeUnavailableError` and `ModelGatewayError` to failed attempts with fixed messages.
  - `InvalidSubmissionError` moved to `app/agents/contract.py`.
- **E2E:** the stack forces `MODEL_PROVIDER=mock` whatever `.env` says. Journey 8/9 now runs the Writer runtime and checks the mock model's limitation text.

## Checks (Step 3.4)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (147 files), ruff check, mypy (147 files), alembic check;
  - pytest **900 passed** (884 plus 16 new: 14 unit runtime tests, 2 integration tests: built-in runtime with `llm_usage` and submission, and a version without a runtime);
  - the real Celery-worker test now runs the built-in Writer runtime and checks its `llm_usage` row;
  - frontend: eslint, typecheck, Vitest **94**, Playwright **14 passed** (journey 8/9 runs the Writer runtime on the mock model), build.
- **Warnings.** pytest's 12 warnings are the known LiteLLM-internal pydantic notices (Step 3.3).
- **Deliberate-bug check** (reverted): removing the `</` escaping of the delimited contract makes the delimiter test fail.
- **Environment:**
  - Docker Desktop had stopped again; it was restarted and the stack came back healthy;
  - the dev DB stays at `0012` (no migration);
  - no live model call was made.

## Step 3.3 — LiteLLM provider adapter (ADR-0020)
- **Owner decisions (2026-11-13):**
  - any LiteLLM provider, configured through settings;
  - offline verification only;
  - one model for every profile.
- **New dependency:** `litellm` 1.109.1 (handoff §3), locked in `uv.lock`. It brings the `openai` SDK, `tiktoken`, `tokenizers`, `huggingface-hub`, `boto3`, `aiohttp` and `httpx`.
- **Settings:**
  - `MODEL_PROVIDER` is `mock` (default) or `litellm`;
  - `MODEL_API_KEY` (secret, redacted, rejected as a placeholder in production) is required unless `MODEL_API_BASE` is set;
  - `MODEL_TIMEOUT_SECONDS` defaults to 60.
  - `.env.example` documents an Anthropic example.
- **`app/llm/litellm_adapter.py`:**
  - offline mode set before import (no price-map, tokenizer or other downloads);
  - callbacks and message logging off, with LiteLLM's loggers routed through ours at WARNING;
  - the key passed per call; retries off; `drop_params`; a non-strict JSON schema when the model supports it;
  - the provider recorded as the routed one (e.g. `anthropic`).
- **Usage capture:**
  - the provider's input, output and cached tokens;
  - the other usage fields plus `reported_via: "litellm"`;
  - the request ID.
  - LiteLLM's `response_cost` is never read.
- **Findings:**
  - `claude-sonnet-5-5` accepts only `temperature=1` in LiteLLM, hence `drop_params`;
  - for Ollama, LiteLLM silently estimates missing token counts (new OD-21);
  - pydantic warns about LiteLLM's internal types, so that one message is filtered.

## Checks (Step 3.3)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (144 files), ruff check, mypy (144 files), alembic check;
  - pytest **884 passed** (870 plus 14 new: 13 unit adapter/settings/hardening tests, 1 integration test writing an `llm_usage` row as the worker role, all offline);
  - frontend: eslint, typecheck, Vitest **94**, Playwright **14 passed**, build.
- **Warnings.** pytest reports 12 warnings, all pydantic `ReadOnly` notices about LiteLLM's internal types. pytest resets warning filters per test; a plain process confirmed the adapter's filter silences them in workers. The old `httpx` deprecation warning did not return.
- **Deliberate-bug check** (reverted): turning LiteLLM retries back on (`num_retries=2`) makes the argument test fail. LiteLLM's offline mock does not retry, so the failure test cannot detect retries by behaviour.
- **Environment:**
  - the local `.env` is unchanged, so it still uses the mock;
  - the dev DB stays at `0012` (no migration);
  - no live provider call was made, by owner decision.

## Step 3.2 — tool registry and gateway (ADR-0019)
- **Owner decisions (2026-11-13):**
  - no tool gets a working implementation yet;
  - a call outside the contract fails the attempt;
  - tool calls go in the API only, with no UI yet.
- **`app/tools/registry.py`:**
  - a `ToolDefinition` for every catalog tool (required access, optional implementation with strict schemas);
  - none implemented, so none available;
  - `usable_grants`.
- **`app/tools/gateway.py`:** `ToolGateway.invoke` checks:
  - the call limit (50 per attempt);
  - the contract grant and its access;
  - arguments, the handler, and the result and its size.
  - Fixed-message `ToolError`s; violations (permission, limit) are remembered.
- **Contract:** `allowed_tools` is a list of `ToolGrant {tool, access}` holding only usable grants.
- **Runner and worker:**
  - `AgentContext.tools` is the gateway;
  - `run_agent` raises the first violation even if the agent swallowed it;
  - the worker maps `ToolError` to a failed attempt with its code.
- **Migration `0012_tool_invocations`:**
  - one row per call (argument hash only), written in its own transaction;
  - RLS tenant and platform policies; worker SELECT and INSERT.
- **API:** `GET …/executions` includes each attempt's `tool_invocations`. Frontend types only, with no UI.

## Checks (Step 3.2)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (142 files), ruff check, mypy (142 files), alembic check;
  - pytest **870 passed** (850 plus 20 new: 18 unit registry/gateway/runner, 1 worker-role integration test recording calls and failing the attempt, 1 API test of `tool_invocations`);
  - frontend: eslint, typecheck, Vitest **94**, Playwright **14 passed**, build.
- **Deliberate-bug check** (reverted): making the gateway forget violations makes 9 tests fail.
- **Environment:** the dev DB is at `0012`, and both roles were re-provisioned; no servers were left running after E2E.

## Step 3.1 — agent contract and submissions (ADR-0018)
- **Owner decisions (2026-11-13):**
  - each attempt's submission is stored in a column on `agent_executions`;
  - `BaseAgent.execute` is synchronous;
  - tasks get a `deliverables` column, filled from confirmed drafts;
  - the executions panel shows submissions.
- **`app/agents/contract.py`:**
  - `TaskContract` (handoff §5.3);
  - `AgentSubmission` with per-criterion `CriterionClaim`s;
  - `validate_submission`, which returns safe issue codes.
- **`app/agents/base.py`:** `BaseAgent` (`execute`, `get_capabilities`, and a `@final` `validate_output`) and `AgentContext`.
- **`app/agents/mock.py`:** `MockAgent` replaces `run_mock_agent`.
- **Runner:**
  - `claim` snapshots the contract data;
  - `build_contract` grants only enabled tools and caps the timeout at 600 s;
  - `run_agent` validates the output;
  - `finish(session, claim, outcome)` stores the submission.
  - The worker maps invalid output to `INVALID_SUBMISSION`.
- **Migration `0011_agent_contract`:**
  - `workflow_tasks.deliverables` (copied on plan confirmation; settable on manual tasks);
  - `agent_executions.submission`, allowed only on SUCCEEDED attempts.
- **Frontend:**
  - the executions panel shows the agent's claims as "not verified yet", plus open questions, assumptions and limitations;
  - the task form has a Deliverables field, and task details list deliverables.

## Checks (Step 3.1)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (137 files), ruff check, mypy (137 files), alembic check;
  - pytest **850 passed** (829 plus 21 new: 17 unit contract/submission/mock agent, 3 runner integration, 1 task deliverables API);
  - frontend: eslint, typecheck, Vitest **94** (2 new: submission display), Playwright **14 passed** (journey 8/9 now adds a deliverable and a criterion, and sees the agent's unverified claim and the mock agent's limitation), build.
- **Deliberate-bug check** (reverted): dropping the missing-claim check makes 3 tests fail.
- **Environment:**
  - Docker Desktop had stopped; it was restarted and the stack came back healthy;
  - the dev DB is at `0011`, and both roles were re-provisioned;
  - no servers were left running after E2E.
- **Mistake, corrected:** `npx prettier` (not a project dependency) was run once by mistake. It reformatted four frontend files, which were restored and re-edited; `package.json` and the lockfile were untouched.

## Step 2.5 — plan confirmation (ADR-0017)
- **Owner decisions (2026-11-13):**
  - when tasks exist, the user chooses whether the draft replaces them or is added;
  - confirmation creates tasks only, and the existing Submit / Mark ready and Start actions come next;
  - warnings need explicit acknowledgement, and errors always block.
- **Migration `0010_plan_confirmation`:** adds `workflows.confirmed_plan_version` and the `PLAN_CONFIRMED` event type.
- **Service `tasks.confirm_plan_draft`:**
  - runs under the workflow lock and revision, and re-validates the draft against the active agents;
  - refuses with `PLAN_DRAFT_INVALID`, `PLAN_WARNINGS_NOT_ACKNOWLEDGED` or `EXISTING_TASKS_MODE_REQUIRED` (all 409);
  - reopens PLANNING from AWAITING_APPROVAL/READY;
  - on replace, removes active tasks as history (shared `_remove_from_plan` with manual removal);
  - creates PENDING tasks and dependencies with their events, then writes `PLAN_CONFIRMED`.
- **API:** `POST …/plan-drafts/{version}/confirm` (Member).
- **Frontend:**
  - "Confirm this draft" in the Plan draft tab (members, editable plans, drafts without errors);
  - `confirm-plan-dialog.tsx` with the Replace/Add choice and the warning acknowledgement;
  - a "Confirmed" badge; success switches to the Tasks tab.

## Checks (Step 2.5)
- **Full gate (`check.ps1 -E2E`) ✔, exit 0:**
  - backend: ruff format (132 files), ruff check, mypy (132 files), alembic check;
  - pytest **829 passed** (824 plus 5 new confirmation integration tests);
  - frontend: eslint, typecheck, Vitest **92** (3 new), Playwright **14 passed** (journey 7 now confirms the draft and sees its task on the Tasks tab), build.
- **Deliberate-bug check** (reverted): skipping the warning-acknowledgement check makes `test_warnings_must_be_acknowledged` fail.
- **Environment:** the dev DB is at `0010` and both roles were re-provisioned; no servers were left running after E2E.

## Step 2.4 — DAG validation and plan preview (ADR-0016)
- **Owner decisions (2026-11-13):** a cyclic model reply is invalid output and is retried; skills no active agent provides are warnings; a separate "Plan draft" tab; any version can be previewed, newest first.
- **`app/planning/dag.py`** (pure functions):
  - `find_cycle` (Kahn) and `stages` (longest-path levels);
  - `analyse_plan`: `DEPENDENCY_CYCLE` (error); `REQUIRED_DEPENDS_ON_OPTIONAL`, `SKILL_NOT_AVAILABLE` and `STAGE_EXCEEDS_PARALLEL_LIMIT` (warnings).
- **`app/planning/schema.py`:** `PlanProposal`/`PlannedTask` moved here (no gateway imports) and the schema now rejects cycles. `plan.py` re-exports the names.
- **API:** `GET …/plan-drafts/{version}` (Viewer) returns the full draft, stages and issues. Skill coverage is computed against the ACTIVE agents' active versions at preview time (`agents_repository.active_capabilities`). An unknown version gets 404 `PLAN_DRAFT_NOT_FOUND`; a version below 1 gets 422.
- **Frontend:**
  - `plan-draft-preview.tsx`: a "Plan draft" tab with a version selector, errors and warnings naming tasks, stage columns of expandable task cards, and risks;
  - "Review draft" in the Requirements status card opens the tab.

## Checks (Step 2.4)
- **Backend gate (`check.ps1 -E2E`, backend part) ✔:**
  - ruff; mypy (131 files); alembic check;
  - pytest **824 passed** (814 plus 10 new: 7 unit DAG/schema, 3 preview integration).
- **Frontend, rerun after two test fixes ✔:**
  - eslint, typecheck;
  - Vitest **89** (4 new);
  - Playwright **14 passed**: journey 7 now opens the preview and checks Stage 1 shows "No problems found.";
  - build.
- **The two test fixes:**
  - A new component test's waits now allow 5 s, because the preview makes two requests in sequence; it timed out under gate load. The assertions are unchanged.
  - An E2E locator now uses an exact match: it also matched the collapsed task details.
- **Deliberate-bug check** (reverted): removing the schema's cycle rejection makes 2 tests fail.
- **Environment:** Docker Desktop's engine failed to start mid-step; the owner restarted Docker. The dev DB stays at `0009`; there is no migration in this step.

## Step 2.3 — plan drafts (ADR-0015)
- **Owner decisions (2026-11-13):** generation starts automatically when the analysis is READY; versioned drafts, applied only on confirmation (2.5); a minimal status UI; at most 25 tasks.
- **Trigger:** a ready analysis calls `engine.request_plan` in the same transaction (`workflow.plan` outbox, `plan_status=PENDING`, `plan_request_id`, `PLAN_REQUESTED`). `POST …/plan-drafts` (Member) regenerates; otherwise 409 `PLAN_NOT_REGENERATABLE`.
- **`app/planning/plan.py`:**
  - the `PlanProposal`/`PlannedTask` schema: catalog skills; deliverables; acceptance criteria with unique IDs; known, non-self dependencies; unique keys; 1–25 tasks. It fits `TaskCreateRequest`.
  - the prompt `plan_generation/v1`, with the analysis and the request delimited;
  - a deterministic mock: parallel tasks per requirement, then a consolidation task;
  - the job: claim → generate (3 attempts) → finish (next immutable draft version, or failure).
- **Celery:** `agentflow.plan_workflow`.
- **Migration `0009`:** `workflow_plans` (immutable via trigger, RLS, version unique per workflow); `workflows.plan_status` and `plan_request_id`; three event types.
- **Grants:** the worker has `SELECT, INSERT` on `workflow_plans`.
- **API:** `plan_status` on the workflow; `GET …/plan-drafts` lists draft summaries.
- **Frontend:** `plan-draft-status.tsx` in the Requirements tab (drafting / failed / ready, with Regenerate for members); polling while pending.
- **Deferred:** cycle detection and the full draft preview are Step 2.4.

## Checks last executed (Step 2.3)
- **`scripts/check.ps1 -E2E` ✔:**
  - ruff; mypy (128 files); alembic check;
  - pytest **814 passed** (786 plus 28 new: 21 unit, 7 integration);
  - eslint, typecheck; Vitest **85** (3 new);
  - Playwright **14 passed**: journey 7 checks that the real worker produces draft v1;
  - build.
- **One test updated for the new chaining:** the analysis test now also expects `PLAN_REQUESTED` after `REQUIREMENTS_ANALYZED`.
- **Deliberate-bug check** (reverted): skipping the unknown-dependency validation makes 2 tests fail.
- **Environment:** Docker Desktop had stopped after the restart; it was started again. The dev DB was migrated to `0009` and re-provisioned. No E2E processes were left running.

## Step 2.2 — structured prompt analysis (ADR-0014)
- **Owner decisions (2026-11-12):** analysis starts automatically when planning starts; bounded retries, then a recorded failure with a user retry; ambiguities are recorded and shown, not blocking; a frontend Requirements panel.
- **Trigger:** `engine.request_analysis` runs on PENDING → PLANNING. In the same transaction it writes a `workflow.analyze` outbox row (identifiers only), sets `analysis_status=PENDING` and `analysis_request_id`, and appends `ANALYSIS_REQUESTED`.
- **`app/planning/analysis.py`:**
  - the strict `PromptAnalysis` schema: unique IDs, catalog-checked skills, credential-like text rejected;
  - the versioned prompt `prompt_analysis/v1`, with the request delimited and settings given as context;
  - a deterministic mock default derived from the request;
  - the job: `claim` (inbox, current request only) → `analyse` (gateway, 3 attempts with 1 s/2 s backoff) → `finish` (READY with `REQUIREMENTS_ANALYZED`, or FAILED with `ANALYSIS_FAILED`; superseded requests ignored).
  - Analysis never changes the workflow's `revision`.
- **Worker:** the Celery task `agentflow.analyze_workflow` (soft limit 300 s; a timeout is recorded as a failure). Outbox route `workflow.analyze`.
- **API:** `WorkflowResponse.analysis_status` and `normalized_requirements`; `POST …/workflows/{id}/analysis` (Member) retries; otherwise 409 `ANALYSIS_NOT_RETRYABLE`.
- **Migration `0008`:** `workflows.analysis_status` and `analysis_request_id`, plus three event types in the event-type check. Downgrade deletes those events first.
- **Mock adapter:** defaults may be functions of the request (`register_default`).
- **Frontend:** a Requirements tab (`requirements-panel.tsx`) showing pending, failed with retry for members, or the analysis as plain text; polling while pending; timeline shows error codes.
- **Tests changed because of new behaviour:**
  - the event-sequence test now expects `ANALYSIS_REQUESTED`;
  - one test selects the dispatch event by type;
  - the dispatch-focused `_world` helper removes the analysis outbox row, so every existing relay assertion stays exact.

## Checks last executed (Step 2.2)
- **`scripts/check.ps1 -E2E` ✔ ("All checks passed"):**
  - ruff; mypy (123 files); alembic check;
  - pytest **786 passed** (761 plus 25 new: 18 unit, 7 integration);
  - eslint, typecheck; Vitest **82 passed** (5 new);
  - Playwright **14 passed**: journey 7 now checks that the real worker's analysis appears on the Requirements tab;
  - build.
- **Deliberate-bug check** (reverted): removing the request-ID guard makes `test_a_stale_delivery_changes_nothing` fail.
- **No E2E processes were left running.** The dev DB was migrated to `0008` and re-provisioned.

## Step 2.1 — model gateway (ADR-0013)
- **Owner decisions (2026-11-12):** usage is persisted from the start (`llm_usage`); models are called from workers only, through a sync gateway; the mock is scripted, with deterministic defaults.
- **`app/llm/`:**
  - `types.py`: `ModelRequest`, `ChatMessage`, `CallContext`, `ProviderUsage`, the `ModelAdapter` protocol and `ModelResponse`.
  - `mock.py`: `MockModelAdapter`, with per-purpose scripts that may raise; `DEFAULT_RESPONSES` (empty until Step 2.2 registers purposes); deterministic usage and request IDs.
  - `gateway.py`: `ModelGateway.complete()` resolves the model (profile `default` → `MODEL_NAME`), validates structured output, records every call, and logs metadata only. `get_model_gateway()` gives one gateway per worker process.
- **`app/services/usage.py`:** writes each record in its own transaction, so usage survives the caller's rollback.
- **Migration `0007`:** the `llm_usage` table with composite FKs; checks for all-or-nothing costs, error code exactly when unsuccessful, non-negative tokens and task-implies-workflow; RLS tenant and platform policies.
- **Roles:** worker grant `SELECT, INSERT` (cannot rewrite history).
- **Settings:** `MODEL_PROVIDER` (`mock` only) and `MODEL_NAME` (`mock-1`).
- **Not yet called by any product code:** Step 2.2 will be the first caller (prompt analysis as a background job). No LiteLLM yet (Phase 3); no pricing (Phase 7).

## Checks last executed (Step 2.1)
- **Backend:** ruff format/check; mypy (118 files); alembic check; pytest **761 passed** (739 plus 22 new: 13 unit, 9 integration).
- **Frontend:** eslint, typecheck, Vitest 77, `next build`.
- **Playwright:** **14 passed** (4.2 min).
  - The first gate run had 1 failure, caused by the environment: every local log (API, worker, Redis connection) stalled together for about 21 minutes, with no errors, and the worker reported that Redis did not reply for 1263 seconds. This looks like the machine or Docker Desktop pausing.
  - A rerun passed fully.
- **Deliberate-bug check** (reverted): not recording failed calls makes 2 tests fail, one unit and one integration.
- **GitHub CI after the v0.1.0 push:**
  - `backend-ci` first failed on GitHub only. Unit-test settings read CI's exported environment variables (`WORKER_DB_PASSWORD`).
  - Reproduced exactly in Linux containers and fixed in `54dc11b`: unit settings are now built from constructor arguments only.
  - `setup-uv@v10` has no moving major tag, so it is pinned in `19f2604`.
  - Now ✔: `backend-ci` at `19f2604`, `frontend-ci` at `54dc11b`.

## Step 1.10 — release v0.1.0
- **CI:**
  - `.github/workflows/backend-ci.yml`: Ubuntu, a PostgreSQL 18.6 service, and Redis 8.10.3 with a password started in a step. It runs `uv sync --locked`, ruff, mypy, migrate/seed/provision, `alembic check` and pytest.
  - `.github/workflows/frontend-ci.yml`: Node 24, `npm ci`, lint, typecheck, Vitest, build.
  - Both have `contents: read` permissions and concurrency groups.
- **Release notes:** `CHANGELOG.md`; README status, layout and CI section updated.
- **CI rehearsal, without a push** (owner decision), running both workflows' commands in Linux containers against the local infrastructure:
  - **backend** (`ghcr.io/astral-sh/uv:python3.12-bookworm`): `uv sync --locked`, ruff, mypy, `alembic check`; pytest **738 passed, 1 skipped** (the Windows-only event-loop test).
  - **frontend** (`node:24-bookworm`, Node 24.22.3), on a container-local copy: `npm ci`, eslint, typecheck, Vitest **77 passed**, `next build`.
  - **It found a real Linux-only failure,** now fixed: mypy rejected `asyncio.ProactorEventLoop` in `tests/unit/test_lifecycle.py`. The call is now under a `sys.platform == "win32"` check, and `mypy --platform linux` is clean.
  - The first backend attempt hit a network timeout downloading a package; a retry with `UV_HTTP_TIMEOUT=180` passed.
- **Verified on GitHub after the push:** see Step 2.1 above; both workflows are green after two CI fixes.
- **Full stack from a clean database:** the Playwright harness resets `agentflow_e2e`, migrates from empty, seeds and provisions, then runs the API (restricted role, RLS), the Celery worker and Beat, PostgreSQL, Redis and a production frontend build. Its journeys cover registration and login, workspace isolation and permissions, agent CRUD, workflow and task CRUD, and mock-worker execution.

## Checks last executed (Step 1.10)
- **`scripts/check.ps1 -E2E` ✔ (exit 0, "All checks passed"):**
  - ruff, mypy, alembic check; pytest **739 passed**, no warnings;
  - eslint, typecheck; Vitest **77 passed**;
  - Playwright **14 passed**; `next build`.
- **Linux CI rehearsals:** both ✔, as above.

## Current implementation state (Step 1.9a)
- **ADR-0012:** resolves OD-13, OD-15 and OD-10, and opens OD-20.
- **Roles (`app/db/roles.py`):**
  - The API connects as `agentflow_api` (`API_DB_USER`/`API_DB_PASSWORD`): NOSUPERUSER, NOBYPASSRLS, NOINHERIT, owns nothing.
  - It has SELECT/INSERT/UPDATE/DELETE on application tables, but not on `alembic_version` or `inbox_messages`.
  - `POSTGRES_USER` is the administrator only: migrations, `app.agents.seed`, provisioning.
  - `uv run python -m app.db.roles provision` provisions both roles; re-run it after migrations.
- **Group roles:** `agentflow_rls_tenant` (the API) and `agentflow_rls_platform` (workers) are NOLOGIN with no privileges. Membership is granted `WITH INHERIT TRUE`, and policies target only these groups.
- **Migration `0006`:**
  - `ENABLE` and `FORCE` RLS on 13 workspace-owned tables;
  - functions `app_current_user_id()`, `app_user_workspace_ids()` (SECURITY DEFINER) and `app_can_join_workspace()`;
  - tenant policies plus read-only built-in agents and versions;
  - the workspace owner visible during registration;
  - joining a workspace only as its owner or with a valid invitation;
  - a platform policy for workers;
  - OD-15: the `uq_agents_workspace_id_lower_name` index.
- **Per-transaction context (`app/db/session.py`):**
  - `TenantSession` with an `after_begin` hook, plus `set_session_user()`, which runs `set_config('app.user_id', …, true)`.
  - It is set by authentication, by registration after creating the user, and by the session responses before reading memberships.
- **Service fix:** `_lock_owned` checks for built-ins before `FOR UPDATE`. RLS blocks locking rows outside the UPDATE policy, so built-ins keep their 403 `AGENT_READ_ONLY` instead of turning into 404.

## Checks last executed (Step 1.9a)
- **`scripts/check.ps1 -E2E` ✔ (exit 0, "All checks passed"):**
  - ruff format/check; mypy (109 files); alembic check clean;
  - pytest **739 passed**, with **no warnings** (the `httpx` deprecation is gone);
  - frontend eslint, typecheck; Vitest **77 passed**;
  - Playwright **14 passed**, with the E2E API running as the restricted role under RLS;
  - `next build`;
  - no E2E processes were left running.
- **Every API integration test runs as a provisioned restricted role** (`agentflow_api_it`), so the whole API suite runs under RLS.
- **New tests:**
  - **`test_row_level_security.py`** (10 tests):
    - RLS is enabled and forced on exactly the expected tables;
    - the API role's attributes, ownership, groups and excluded tables;
    - cross-tenant reads, inserts, updates, deletes and moves with **no application filter**;
    - no rows without a context, while built-ins stay readable;
    - built-ins are read-only;
    - no leftover context on the same pooled connection after commit or rollback;
    - joining a workspace only by invitation;
    - policies target only the group roles;
    - the case-insensitive name index.
  - **`test_agents_service.py`:** four concurrent case-variant creates leave exactly one agent; the others get `AGENT_NAME_TAKEN`.
  - **`test_config.py`:** the API URL, the required password, and the production placeholder rejection.
- **Migration stairway, downgrade to base and rollback-reapply** pass with `0006`. The dev DB was upgraded to `0006`.
- **Deliberate-bug checks** (each reverted afterwards), both caught:
  - roles provisioned with `BYPASSRLS`: 7 of 10 RLS tests fail;
  - the authentication context removed: 48 API test errors.

## Deviations and findings
- **Schema owner.** It stays the administrator (`POSTGRES_USER`), not ADR-0007's planned non-superuser owner; tracked as OD-20. Applications never connect as it.
- **Worker policy.** It is unscoped: the relay and cleanup are cross-tenant. The worker is still limited by its table grants (ADR-0010).
- **Context storage.** The user is kept on `session.info`, not in a contextvar.
- **Tables outside RLS,** as ADR-0007 designed: `users`, `auth_sessions`, `refresh_tokens`, `workspace_invitations`, `inbox_messages`.
- **Pre-existing flaky test fixed.** `test_tokens.py` built its claims at collection time. Once the suite passed 5 minutes, the `nbf` case became valid, and every other case was being rejected for expiry rather than its own reason. Claims are now built when each test runs, and each case first checks that a baseline token is valid.

## Known issues / limitations
- **OD-20:** a non-superuser schema owner for migrations, before any hosted deployment.
- **OD-21 (resolved in 7.1):** token counts are recorded with `usage_source`; counts from providers the price list does not mark as reporting usage are `estimated`.
- **Prices:** only the mock provider is priced. Real providers need their published prices added to `app/llm/pricing.json` under a new version; until then their calls stay unpriced and do not count toward budgets.
- **Budget cap is soft:** attempts already running when the budget is reached finish (ADR-0040).
- **Load-sensitive E2E:** under heavy CPU load from other local work, E2E journeys can exceed their timeouts (journey 5 twice) or race a workflow refresh (journeys 12 and 14 in 8.2: "This workflow changed" after "Start planning"). Run the gate with the machine otherwise idle.
- **Live provider path unverified:** Step 3.3 was verified offline only, by owner decision.
- **OD-14:** trusted proxy IP handling, before hosted deployment.
- **OD-19:** the hosted frontend must share a host with the API (CSRF cookie readability); a CSP with nonces is not set yet.
- **Recovery latency** (ADR-0029): a crashed attempt keeps its slot for up to about 13 minutes; on the Windows solo pool, an attempt slower than that can be recovered while still running (its result is then discarded).
- **Readiness depends on workers** (ADR-0027): the API reports not ready without a running worker and Beat.
- **Celery:** time limits are not enforced by the Windows `solo` pool, only by Linux prefork. Exactly one Beat must run. Dispatch latency is up to 5 s.
- **Polling:** live updates poll, since there is no SSE endpoint. The dashboard makes 13 count requests, and Activity covers only the 10 newest workflows.
- **Still open:** the dev-only `minimatch` finding and the Redis licence review.

## Blockers
None.

## Next exact action
1. **Push Step 8.2** on the owner's go-ahead, and confirm CI on GitHub.
2. **Step 8.3 (artifact management):** present a short plan and get the owner's go-ahead.
3. **Before any hosted deployment:** settle OD-14, OD-19 and OD-20.

## Live model provider: Gemini (2026-11-26)
- **Configuration** (local `.env` only, gitignored, never committed): `MODEL_PROVIDER=litellm`, `MODEL_NAME=gemini/gemini-3.5-flash-lite`, the owner's `MODEL_API_KEY`, `MODEL_TIMEOUT_SECONDS=180`.
- **Key check:** the key lists Gemini models (HTTP 200).
- **Model availability:**
  - `gemini-2.5-flash` is retired for new users (404, Google recommends `gemini-3.8-flash`);
  - `gemini-3.8-flash`, `gemini-3.5-flash` and `gemini-3.1-flash-lite` returned 503 "high demand" during the test window;
  - `gemini-3.5-flash-lite` answered.
- **Live smoke test:** a structured call through `LiteLLMAdapter` (LiteLLM 1.109.1 reports schema support for these models) returned schema-valid JSON in 2.2 s, with provider-reported usage (26 input, 41 output tokens).
- **Not yet done:**
  - a full project on the live model;
  - prices: Gemini isn't in `app/llm/pricing.json`, so its calls are recorded unpriced and don't count toward budgets until published prices are added under a new price-list version.
- **Test isolation:** `tests/conftest.py` now forces `MODEL_PROVIDER=mock` and blanks `MODEL_API_KEY` for the whole test session, so a real key in `.env` can never be used by tests. A guard test in `test_infrastructure.py` checks this.

## Owner's tempconv project: rework improvements (2026-11-27)
- **What happened.** The owner ran `tempconv` from the UI. The tests (written for click's `CliRunner`) did not match the CLI (argparse), and all 7 tests failed.
  - **Round 1:** the tests' owner was asked, but saw only its own file and returned it unchanged (no commit), so the gate re-ran on the same commit.
  - **Round 2:** it guessed again; the gate failed, and the project was BLOCKED.
- **Fixes (ADR-0056, "Lessons from the tempconv run"):**
  - fix tasks get the rest of the project as read-only `dependency_files`;
  - `deterministic/v4` refuses no-op fixes (`FIX_UNCHANGED`, retried with a fixed corrective sentence);
  - rounds count only since a person last resumed from BLOCKED;
  - fix tasks are titled after the original task.

  The mock Developer now changes its files for fixes, building on `current_files`. The runner reads workspaces through `runner.project_workspaces()`, which tests point at their own root.
- **Checks:** a full backend gate. Format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1353 passed, 2 skipped**. Frontend lint and typecheck pass.
- **Result.** After deploying, the project was resumed as its owner. The gate failed and named `cli.py` and the tests, so two fix tasks were created, written by Gemini and applied. The **gate passed** (compile and tests), and the project was **COMPLETED with a VERIFIED package** (6 files).

## Live run 10: a real Gemini project completes on its own (2026-11-27)
- **Plan:** 3 tasks, built, verified and applied in about 75 s, reaching 76%.
- **First gate:** compile passed and tests failed. The fix task could not be created: the dev database's worker role had not been re-provisioned after Step 9.9 added its INSERT grant (`permission denied for table workflow_tasks`), and the run stayed RUNNING.
- **After re-provisioning** (`uv run python -m app.db.roles provision`) and a new integration request, the stale run closed as `WORKER_LOST` and:
  - the gate failed;
  - **one fix task** was created for the owner of the failing test file, written by Gemini, verified and applied;
  - **the gate passed** (compile and tests);
  - **the project was COMPLETED with a VERIFIED package** `wordcount-a2f12175.zip`: 6 files (`pyproject.toml`, `README.md`, `src/wordcount/__init__.py`, `cli.py`, `counter.py`, `tests/test_wordcount.py`) plus report and manifest, checksum verified.
- **Follow-up fix:** the recovery sweep now closes integration runs left RUNNING past the stale limit and requests a new run (ADR-0056, "Lost runs"), so such a crash can no longer leave a project waiting.
- **Lesson:** after any change to `WORKER_GRANTS`, re-provision the roles (`CLAUDE.md` already says so; the step was missed for the dev database).
- **Checks:** a full backend gate run alone. Format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1352 passed, 2 skipped** (17 min 13 s).

## Step 9.9 — integration rework (ADR-0056, 2026-11-27)
- **When the gate fails with `CHECKS_FAILED`,** instead of blocking (while fewer than `MAX_FIX_ROUNDS` = 2 failed runs have asked already), the platform adds a **fix task** for each current owner of the files the failing output names, or for every owner when none is named. Each fix task:
  - keeps the same scope, skills, agent version and criteria, plus one `integration` criterion, and is required;
  - is linked to the original task and the failed run (migration `0035`: `fixes_task_id` and `fixes_integration_id`);
  - gets contract v5 with `integration_feedback` (the failed output, capped) and `current_files` (its scope's committed files, read with workspace path checks), both as delimited data.

  Once accepted and applied, the gate runs again. Past the limit, or with `NOT_RUN`, the project blocks for people as before. Workers may INSERT into `workflow_tasks`.
- **Also fixed:**
  - **Test-only submissions** (live run 9): a task owning only test files may propose only tests (`DeveloperOutputs` needs at least one file or test, not a non-empty `proposed_files`).
  - **A timed-out sandbox run** stays "timed out" even when the container cleanup's Docker calls are slow (cleanup is best-effort).
- **Tests:** `tests/integration/test_integration_rework.py` (failing gate → fix for the named file's owner → fix task through the real jobs → gate passes → COMPLETED; the round limit → BLOCKED; newest-owner attribution). The tests of the blocking path turn rework off explicitly.
- **Checks:** a full backend gate run alone. Format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1351 passed, 2 skipped** (20 min 46 s).
  - Two earlier gate runs were invalid or flaky. One overlapped a second test session on the shared test database (role passwords reset mid-run). The other was under heavy load (sandbox timeout cleanup, now fixed; a test helper claimed a stale dispatch, now hardened).
- **Live Gemini run 9** (before the test-only fix) built 3 of 5 tasks, then escalated the tests-only task (`SCHEMA_INVALID`). The rework flow was not reached; the next live run follows this commit.

## First real-model project runs (Gemini, 2026-11-26)
The full stack (API :8010, Celery worker and Beat) ran against the dev database with `gemini/gemini-3.5-flash-lite`, driven through the real API by a script. Eight runs; each one surfaced a gap that the mock model hid:

| Run | What happened | Fix |
|---|---|---|
| 1 | Gemini refused the analysis and plan schemas with HTTP 400 ("too many states") | ADR-0055: providers get the schema without value bounds; the gateway still validates the full model |
| 2 | Planning worked, but tasks went to Writer and QA, which can't produce files, or needed skills no agent had; the stall showed as "Building" | Project tasks may only need the Developer's skills (schema and prompt); progress flags READY tasks with no agent as needing attention |
| 3 | The plan sometimes omitted `project` (optional in the shared schema) | `ProjectPlanProposal` requires it (prompt `software_plan/v3`) |
| 4 | The driver's connection dropped | Driver only; it now retries |
| 5 | Developer replies were empty: `outputs` was untyped in the schema the provider enforced, and lower bounds had been stripped | Typed `<Runtime>Submission` reply schemas; `minItems`/`minLength` kept |
| 6 | Verification refused files as deliverables (`DELIVERABLE_MISSING`) and an extra test outside the scope | `deterministic/v3`: a project task's files are its deliverables; out-of-scope extra tests only warn and are never applied; the contract states the scope rule |
| 7 | Plans often omitted `effort_points` (optional per task) | `ProjectPlannedTask` requires `file_scope` and `effort_points` (`software_plan/v4`) |
| 8 | **End to end:** planned, 3 tasks built, verified and applied, progress 0→15→53→76%, then integration ran in the sandbox: compile passed, tests failed (`No module named 'wordcount'`, src layout) | Python checks run with `PYTHONPATH=src` and `--import-mode=importlib` (the generated code had two same-named test files); profiles state their layout `conventions` (`software_plan/v5`) |

- **Resuming run 8** (BLOCKED → RUNNING, no new model calls) re-ran the gate on the same code. The imports then worked: **2 tests passed and 1 failed**, because a Gemini-written test expects 18 characters for `"Hello world\nFoo bar"`, which has 19.
- **The gate correctly kept the project from COMPLETED** (NEEDS_ATTENTION).
- **A PARTIAL package was created** on the owner's behalf: `wordcount-8b51468d-partial.zip` (6 files plus report and manifest, checksum verified) in local artifact storage.
- **Usage:** run 8 made 15 model calls, about 24k input and 9k output tokens. All calls were unpriced, because Gemini is not in the price list.
- **Remaining gap:** a failed integration needs a person (resume, replan or a partial package). Automatic targeted rework that feeds check failures to the responsible task is the next feature that would let such a project finish by itself.
- **Leftover projects:** the stuck or failed projects from runs 1–7 remain in the dev database (local data only).

## Post-release fix — sandbox cleanup on Linux (CI)
- **Push:** `main` (`a1ca9cc..6332bcc`) and tag `v0.2.0` were pushed on the owner's go-ahead (2026-11-26). `frontend-ci` passed.
- **`backend-ci` failure:** 1 of 1338 tests failed: `test_the_mock_project_passes_its_real_sandbox_checks` with `PermissionError: Operation not permitted`. The owner supplied the CI log line.
  - **Cause:** the container ran as uid 10001, so `__pycache__` folders that `compileall` created in the throwaway copy belonged to 10001, and the runner (uid 1001) could not delete them when the temp folder was removed.
  - **Why only CI:** Docker Desktop on Windows hides ownership. The other sandbox tests passed on CI because they created no folders in `/work`.
- **Fix** (`app/sandbox/runner.py`, ADR-0050 amended):
  - the container runs as the calling uid:gid on Linux and macOS, still never root (falls back to 10001 for a root caller or on Windows);
  - temp-copy cleanup is best-effort, so a leftover folder cannot fail a finished run.
- **Tests:** a cleanup regression test (nested folders and `compileall` output are removed) and a container-user test (never root). The uid assertion now expects the calling user.
- **Local gate:** format, lint, `mypy app tests alembic` and `alembic check` clean; `uv run pytest` **1339 passed, 2 skipped**.
- **Reproduction attempts:** unit (909 passed) and integration (419 passed, sandbox skipped) suites passed on Linux in local containers. Running the sandbox tests in a container with access to the host Docker daemon was not permitted, so the Linux fix is confirmed by CI.
