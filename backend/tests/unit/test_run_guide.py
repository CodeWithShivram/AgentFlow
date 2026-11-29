"""The build report's run guide (Step 9.22, ADR-0067): exact commands from the packaged files."""

from app.projects.package_job import RUN_PORT, run_commands
from app.projects.packaging import build_report
from app.projects.profiles import PROFILES

WEB = PROFILES["python-3.12-web"]
CLI = PROFILES["python-3.12"]


def test_web_apps_run_with_uvicorn_on_port_8001() -> None:
    paths = ["README.md", "src/shop/__init__.py", "src/shop/main.py", "static/index.html"]
    commands = run_commands(WEB, paths)
    assert commands[0] == f"PYTHONPATH=src uvicorn shop.main:app --port {RUN_PORT}"
    assert RUN_PORT == 8001 and "http://localhost:8001" in commands[-1]


def test_command_line_tools_run_as_modules_and_others_point_at_the_readme() -> None:
    assert run_commands(CLI, ["src/wc/__init__.py", "src/wc/__main__.py"])[0] == (
        "PYTHONPATH=src python -m wc --help"
    )
    assert run_commands(CLI, ["src/wc/core.py"]) == ["# See README.md for how to run it."]
    assert run_commands(PROFILES["node-24-typescript"], ["src/index.ts"]) == [
        "# See README.md for how to run it."
    ]


def test_the_report_has_a_run_section_only_when_there_are_commands() -> None:
    common = {
        "project": {"name": "shop", "stack_profile": "python-3.12-web", "architecture": "a"},
        "label": "VERIFIED",
        "head_sha": "a" * 40,
        "tasks": [],
        "checks": [],
        "setup": ["pip install x"],
        "entries": [],
        "excluded": 0,
    }
    report = build_report(**common, run=["uvicorn shop.main:app --port 8001"])  # type: ignore[arg-type]
    assert "## Run it\n\n```\nuvicorn shop.main:app --port 8001\n```" in report
    assert "## Run it" not in build_report(**common)  # type: ignore[arg-type]


def test_the_report_lists_what_a_change_changed() -> None:
    report = build_report(
        project={"name": "shop", "stack_profile": "python-3.12-web", "architecture": "a"},
        label="VERIFIED", head_sha="a" * 40, tasks=[], checks=[], setup=[], entries=[], excluded=0,
        changes={"added": ["src/x.py"], "changed": ["README.md", "static/app.js"], "removed": []},
    )  # fmt: skip
    assert "## Changes from the previous version" in report
    assert "- Added (1): `src/x.py`" in report
    assert "- Changed (2): `README.md`, `static/app.js`" in report
    assert "- Removed (0): none" in report


def test_react_sites_run_with_npm() -> None:
    react = PROFILES["node-24-react"]
    assert run_commands(react, ["package.json", "index.html", "src/App.tsx"])[:2] == [
        "npm install",
        "npm run dev",
    ]
    assert run_commands(react, ["src/App.tsx"]) == ["# See README.md for how to run it."]
