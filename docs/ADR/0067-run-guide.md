# ADR-0067: A run guide in every package

- Status: Accepted
- Date: 2026-11-28
- Implements: Step 9.22
- Amends: ADR-0052 (build report)

## Context
- **People did not know how to start a downloaded project.** The build report told them how to set up and test it, but not how to run it.
- **Port clashes:** generated web apps used uvicorn's default port 8000, the port AgentFlow's API used then. That led to confusion while both ran.

## Decision
- **A "Run it" section in the build report,** built from the packaged files by `package_job.run_commands` (pure):
  - **Web profile** (an app at `src/<package>/main.py`): `PYTHONPATH=src uvicorn <package>.main:app --port 8001`, the Windows PowerShell form, and the URL to open.
  - **Python command-line tools** (`src/<package>/__main__.py`): `PYTHONPATH=src python -m <package> --help`.
  - **Anything else:** a pointer to the README. Nothing is guessed.
- **Port 8001** (`RUN_PORT`) avoids uvicorn's default 8000. The planner asks web READMEs to use the same command (`software_plan/v9`).

## Consequences
- **Every VERIFIED and PARTIAL package says how to run it,** with exact commands that match its files.
- **The guide is only as good as the profile conventions** (the package under `src/`). Projects outside them get the README pointer.
