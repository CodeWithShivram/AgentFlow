# Test Cases

The suite has **1,742 automated test cases**: 1,498 backend, 226 frontend component tests and 18 Playwright end-to-end journeys. The complete per-test record (name, module, duration, outcome) of the 2026-11-29 run is machine-readable in:

- `evidence/backend-pytest-junit.xml` (1,498 cases)
- `evidence/frontend-vitest-junit.xml` (226 cases)
- `evidence/frontend-e2e-junit.xml` and `evidence/frontend-e2e.txt` (18 end-to-end journeys)

Below are representative cases for the critical behaviours, each mapped to the real test that implements it. **Actual results are from the 2026-11-29 run:** every case listed passed.

| ID | Description | Preconditions | Steps (test) | Expected | Actual | Status |
|---|---|---|---|---|---|---|
| TC-AUTH-01 | Refresh-token reuse revokes the session | Signed-in user | `test_auth_api.py::test_reusing_a_rotated_refresh_token_revokes_the_whole_session` | 401; session revoked | As expected | PASS |
| TC-AUTH-02 | Unsafe request without the session's CSRF token is refused | Signed-in user | `test_auth_api.py::test_unsafe_authenticated_requests_require_the_session_csrf_token` | 403 | As expected | PASS |
| TC-RLS-01 | API role cannot read another workspace's rows | Two workspaces | `test_row_level_security.py` | No rows visible | As expected | PASS |
| TC-RLS-02 | RLS enabled and forced on exactly the workspace tables | Migrated DB | `test_rls_is_enabled_and_forced_on_exactly_the_workspace_tables` | Set equality | As expected | PASS |
| TC-WF-01 | Only allowed actors may make each transition | — | `test_state_machine.py` (312 parametrised cases) | Allowed / refused per matrix | As expected | PASS |
| TC-WF-02 | Plan confirmation: warnings must be acknowledged | Plan draft | `test_plan_generation.py::test_warnings_must_be_acknowledged` | Refused until acknowledged | As expected | PASS |
| TC-EX-01 | Scheduler respects parallel limit and dependency order on random graphs | Mock agents | `test_execution_scenarios.py::test_random_graphs_respect_the_limit_and_dependency_order` | Never above limit; order kept | As expected | PASS |
| TC-EX-02 | Publish happens after the claim is committed | Outbox row | `test_background_execution.py::test_publish_happens_outside_any_open_transaction` | No open transaction | As expected | PASS |
| TC-VR-01 | Only platform verification completes a task (trigger) | Task | `test_verification.py::test_only_platform_verification_can_complete_a_task` | Direct write refused | As expected | PASS |
| TC-SP-01 | A mock project passes its real sandbox checks | Docker, images | `test_project_integration.py::test_the_mock_project_passes_its_real_sandbox_checks` | Gate PASSED | As expected | PASS |
| TC-SP-02 | Failing gate asks the file owner for a fix, then completes | Built project | `test_integration_rework.py::test_a_failing_gate_asks_the_owner_for_a_fix_and_then_completes` | Fix task, then COMPLETED | As expected | PASS |
| TC-SP-03 | Code and tests failures get one joint fix | Built project | `test_integration_rework.py::test_a_failure_in_code_and_its_tests_gets_one_joint_fix` | One fix owning both scopes | As expected | PASS |
| TC-SP-04 | React starter passes typecheck, tests, build, browser + screenshot | Docker, React image | `test_react_profile.py::test_the_starter_project_passes_every_check_with_a_screenshot` | All checks pass, PNGs | As expected | PASS |
| TC-SP-05 | Missing expected text names what the page shows | React image | `test_react_profile.py::test_a_missing_text_names_what_the_page_shows_instead` | Message includes page text | As expected | PASS |
| TC-SP-06 | Preview serves the app without internet or host access | Docker | `test_preview_sandbox.py::test_a_preview_serves_the_app_without_internet_or_host_access` | Page 200; egress/host blocked; cleanup | As expected | PASS |
| TC-SP-07 | A secret anywhere refuses the whole package | Workspace with a secret | `test_packaging.py::test_secrets_refuse_the_whole_package` (5 secret kinds) | Package refused | As expected | PASS |
| TC-SB-01 | Sandbox timeouts kill and remove the container | Docker | `test_sandbox.py::test_timeouts_kill_and_remove_the_container` | Timed out; container gone | As expected | PASS |
| TC-MK-01 | Stored key never returned; ciphertext bound to row/workspace/provider | — | `test_model_keys.py`, `test_model_keys_api.py` | Hint only; moved value fails | As expected | PASS |
| TC-MK-02 | Out-of-credit key rests and the next key serves | Two keys | `test_model_keys_api.py::test_a_key_test_runs_in_the_worker_and_calls_record_the_key` | Rest + usage per key | As expected | PASS |
| TC-MK-03 | Malformed request does not fail over | Keys | `test_model_keys.py::test_errors_that_fail_with_any_key_do_not_fail_over` | One call; error | As expected | PASS |
| TC-AT-01 | Idle running project is reported as stalled after 15 min | — | `test_attention.py::test_an_idle_running_project_stalls_after_the_threshold` | STALLED | As expected | PASS |
| TC-DB-01 | Every migration upgrades and downgrades one step | Empty DB | `test_migrations.py::test_every_revision_upgrades_and_downgrades_one_step` | No errors | As expected | PASS |
| TC-FE-01 | Build it for me starts the server autopilot (Strict Mode) | — | `build-for-me.test.tsx` | POST /autopilot | As expected | PASS |
| TC-FE-02 | Model keys card never shows a key; adds with all fields | — | `model-keys.test.tsx` | Hint only; POST body | As expected | PASS |
| TC-FE-03 | Build-quality panel never shows 0% for nothing measured | — | `build-quality.test.tsx` | "Not measured" | As expected | PASS |
| TC-E2E-01 | Register creates an account and a personal workspace | Disposable stack | `e2e/auth.spec.ts` journey 1 | Signed in, workspace shown | As expected | PASS |
| TC-E2E-02 | Expired access token refreshes silently; a dead session returns to sign-in | Disposable stack | `e2e/auth.spec.ts` journey 10 | Silent refresh, then sign-in | As expected | PASS |
| TC-E2E-03 | A viewer can read but not change anything | Two users | `e2e/permissions.spec.ts` journey 11a | Actions unavailable | As expected | PASS |
| TC-E2E-04 | Describe software, approve the plan, download the verified project | Docker, sandbox images | `e2e/projects.spec.ts` journey 15 | VERIFIED ZIP downloads | As expected (1.2 min) | PASS |
| TC-E2E-05 | Pre-assigned tasks run by themselves; the dependent one after both are verified | Disposable stack | `e2e/workflows.spec.ts` journey 12 | Order respected | As expected | PASS |

## Skipped cases (2)

| Test | Reason |
|---|---|
| `tests/unit/test_artifact_storage.py:116` | Creating symlinks needs a Windows privilege this machine does not grant |
| `tests/integration/test_sandbox.py:182` | Same (symlink creation); both run on Linux CI |
