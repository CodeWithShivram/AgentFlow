"""Build quality (Step 9.39, ADR-0083): how often software projects pass their checks the first
time, and how many fix rounds the others needed, per stack. Computed from stored integration
gate runs only (ADR-0041, ADR-0043 rules: every rate has its numerator and denominator, and is
null when nothing was measured).

A project counts in the period its first decided gate run (PASSED or FAILED; NOT_RUN means the
checks never ran) was recorded. Re-checks are ignored. Fix rounds are the FAILED gate runs before
the first PASSED one.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IntegrationStatus, ProjectIntegration, Workflow
from app.models.project_integration import GATE
from app.schemas.metrics import Rate
from app.services.authorization import WorkspaceAccess
from app.services.metrics import rate

DECIDED = (IntegrationStatus.PASSED, IntegrationStatus.FAILED)


class StackQuality(BaseModel):
    stack_profile: str
    projects: int
    passed_first_time: Rate
    passed_eventually: Rate
    # Mean fix rounds of the projects that passed (null when none passed).
    average_fix_rounds: float | None


class BuildQualityResponse(BaseModel):
    days: int
    overall: StackQuality
    stacks: list[StackQuality]


@dataclass
class _Tally:
    projects: int = 0
    first: int = 0
    passed: int = 0
    rounds: list[int] = field(default_factory=list)

    def add(self, statuses: list[IntegrationStatus]) -> None:
        self.projects += 1
        self.first += statuses[0] == IntegrationStatus.PASSED
        if IntegrationStatus.PASSED in statuses:
            self.passed += 1
            self.rounds.append(statuses.index(IntegrationStatus.PASSED))

    def result(self, stack: str) -> StackQuality:
        return StackQuality(
            stack_profile=stack,
            projects=self.projects,
            passed_first_time=rate(self.first, self.projects),
            passed_eventually=rate(self.passed, self.projects),
            average_fix_rounds=round(sum(self.rounds) / len(self.rounds), 2)
            if self.rounds
            else None,
        )


def summarize(
    runs: list[tuple[uuid.UUID, str, IntegrationStatus, datetime]], since: datetime, days: int
) -> BuildQualityResponse:
    """Pure: (workflow id, stack, status, created_at) of decided gate runs, oldest first."""
    by_project: dict[uuid.UUID, list[tuple[str, IntegrationStatus, datetime]]] = defaultdict(list)
    for workflow_id, stack, status, created in runs:
        by_project[workflow_id].append((stack, status, created))
    overall = _Tally()
    stacks: defaultdict[str, _Tally] = defaultdict(_Tally)
    for project in by_project.values():
        stack, _, first_at = project[0]
        if first_at < since:
            continue
        statuses = [status for _, status, _ in project]
        overall.add(statuses)
        stacks[stack].add(statuses)
    return BuildQualityResponse(
        days=days,
        overall=overall.result("all"),
        stacks=[stacks[name].result(name) for name in sorted(stacks)],
    )


async def build_quality(
    session: AsyncSession, access: WorkspaceAccess, days: int, now: datetime | None = None
) -> BuildQualityResponse:
    since = (now or datetime.now(UTC)) - timedelta(days=days)
    rows = await session.execute(
        select(
            ProjectIntegration.workflow_id,
            ProjectIntegration.stack_profile,
            ProjectIntegration.status,
            ProjectIntegration.created_at,
        )
        .join(
            Workflow,
            (Workflow.id == ProjectIntegration.workflow_id)
            & (Workflow.workspace_id == ProjectIntegration.workspace_id),
        )
        .where(
            ProjectIntegration.workspace_id == access.workspace_id,
            ProjectIntegration.purpose == GATE,
            ProjectIntegration.status.in_(DECIDED),
            Workflow.deleted_at.is_(None),
        )
        .order_by(ProjectIntegration.created_at, ProjectIntegration.id)
    )
    return summarize([tuple(row) for row in rows.all()], since, days)  # type: ignore[misc]
