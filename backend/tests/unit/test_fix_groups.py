"""Joint fixes (ADR-0081): which responsible tasks share one fix task (pure rules)."""

import uuid

from app.models import WorkflowTask
from app.projects.integration_rework import fix_groups

TESTS = ("tests/",)
SHARED = ("pyproject.toml", "README.md")


def _task(scope: list[str], skills: tuple[str, ...] = ("code_generation",)) -> WorkflowTask:
    return WorkflowTask(id=uuid.uuid4(), file_scope=scope, required_skills=list(skills))


def test_the_tests_owner_joins_the_ui_owner() -> None:
    setup, api = _task(["pyproject.toml", "README.md"]), _task(["src/"])
    ui, tests = _task(["static/"], ("ui_development",)), _task(["tests/"])
    groups = fix_groups([setup, api, ui, tests], TESTS, SHARED)
    assert groups == [[setup], [api], [ui, tests]]


def test_without_a_ui_owner_the_code_owner_leads_not_the_setup_task() -> None:
    setup, code, tests = _task(["pyproject.toml", "README.md"]), _task(["src/"]), _task(["tests/"])
    assert fix_groups([setup, code, tests], TESTS, SHARED) == [[setup], [code, tests]]


def test_unattributed_or_one_sided_failures_keep_one_fix_per_owner() -> None:
    code, tests = _task(["src/"]), _task(["tests/test_app.py"])
    assert fix_groups([code, tests], TESTS, SHARED, attributed=False) == [[code], [tests]]
    assert fix_groups([tests], TESTS, SHARED) == [[tests]]
    assert fix_groups([code], TESTS, SHARED) == [[code]]
