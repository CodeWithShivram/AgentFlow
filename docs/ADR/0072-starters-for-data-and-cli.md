# ADR-0072: Starter files for data apps and command-line tools

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.27
- Amends: ADR-0061 (starter files)

## Context
- **SQLite apps failed their first run the same way.** The live smoke test's most common first-gate failure was generated API tests failing with `sqlite3.OperationalError: no such table`. The app created its tables at startup, but the tests used `TestClient(app)` without `with`, so startup never ran.
- **Command-line projects had no starters,** so their entry points and tests varied, and the run guide (ADR-0067) only finds `src/<package>/__main__.py`.

## Decision
- **Web starters:**
  - `src/<package>/main.py` now has a FastAPI `lifespan` that creates the tables, then sample data.
  - A new `tests/test_api.py` opens `with TestClient(app) as client:` so startup runs first.
  - The profile conventions and the planner (`software_plan/v11`) say the same.
- **Command-line profile (`python-3.12`) starters:** `src/<package>/__main__.py` with `main(argv) -> int` (argparse) and `tests/test_cli.py` calling `main([])`. The conventions name that entry point.
- **The package name fills in content too.** When a scope shows the package (`src/<package>/…`), `<package>` in a starter's content is replaced as well as in its path. Test-folder scopes keep the placeholder, and the starter rule asks for real names.
- **A sandbox test proves the starters work:** a project made only of the web starters, plus a stylesheet and a script, passes all four checks.

## Consequences
- **The most common real first-run failure is designed out,** subject to the model following the starters. The live smoke test measures whether it does.
- **Starter content is platform text** and is kept valid by the sandbox test.
