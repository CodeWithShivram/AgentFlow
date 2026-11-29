"""Build quality (ADR-0083): first-time passes and fix rounds from gate runs (pure rules)."""

import uuid
from datetime import UTC, datetime, timedelta

from app.models import IntegrationStatus
from app.services.build_quality import summarize

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
P, F = IntegrationStatus.PASSED, IntegrationStatus.FAILED


def _runs(stack: str, statuses: list[IntegrationStatus], start: datetime) -> list[tuple]:  # type: ignore[type-arg]
    project = uuid.uuid4()
    return [(project, stack, s, start + timedelta(minutes=i)) for i, s in enumerate(statuses)]


def test_first_time_passes_eventual_passes_and_fix_rounds_per_stack() -> None:
    day = NOW - timedelta(days=1)
    runs = [
        *_runs("node-24-react", [P], day),  # first time
        *_runs("node-24-react", [F, F, P], day),  # two fix rounds
        *_runs("node-24-react", [F, F, F], day),  # never passed
        *_runs("python-3.12-web", [F, P], day),  # one fix round
    ]
    result = summarize(sorted(runs, key=lambda r: r[3]), NOW - timedelta(days=30), 30)

    react, web = result.stacks
    assert react.stack_profile == "node-24-react" and react.projects == 3
    assert (react.passed_first_time.numerator, react.passed_first_time.denominator) == (1, 3)
    assert (react.passed_eventually.numerator, react.passed_eventually.denominator) == (2, 3)
    assert react.average_fix_rounds == 1.0  # (0 + 2) / 2 passed projects
    assert web.average_fix_rounds == 1.0 and web.passed_first_time.value == 0.0
    assert result.overall.projects == 4
    assert (result.overall.passed_first_time.numerator, result.overall.projects) == (1, 4)


def test_projects_count_in_the_period_of_their_first_run_and_nothing_is_null_not_zero() -> None:
    old = _runs("python-3.12", [P], NOW - timedelta(days=40))
    result = summarize(old, NOW - timedelta(days=30), 30)
    assert result.stacks == [] and result.overall.projects == 0
    assert result.overall.passed_first_time.value is None
    assert result.overall.average_fix_rounds is None
