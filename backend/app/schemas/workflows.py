"""Workflow and task API models (ADR-0009). Budget naming follows OD-5: `budget_limit`."""

import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.models import (
    AnalysisStatus,
    AutonomyPolicy,
    ExecutionStatus,
    PauseReason,
    PlanStatus,
    TaskStatus,
    ToolInvocationStatus,
    VerificationOutcome,
    WorkflowEventType,
    WorkflowKind,
    WorkflowStatus,
)
from app.schemas.agents import Capability, SafeText, Slug, not_blank

_FORBID = ConfigDict(extra="forbid")
# Matches workflows.budget_limit NUMERIC(12, 4); the cap keeps values well inside it.
BudgetLimit = Annotated[
    Decimal,
    Field(ge=0, le=Decimal("1000000"), max_digits=12, decimal_places=4, allow_inf_nan=False),
]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Za-z]{3}$", to_upper=True)]
Reason = Annotated[SafeText, StringConstraints(max_length=500)]
MAX_PROMPT_LENGTH = 20_000


def _json_size_limit(value: dict[str, Any] | None) -> dict[str, Any] | None:
    if value is not None and len(json.dumps(value)) > 20_000:
        raise ValueError("expected_output_schema is too large (max 20,000 characters)")
    return value


class WorkflowSettings(BaseModel):
    model_config = _FORBID

    autonomy_policy: AutonomyPolicy = AutonomyPolicy.APPROVAL_REQUIRED
    budget_limit: BudgetLimit | None = None
    currency: Currency = "USD"
    max_parallel_tasks: int = Field(default=3, ge=1, le=100)
    allow_dynamic_agent_proposals: bool = False
    deadline: AwareDatetime | None = None

    @field_validator("deadline")
    @classmethod
    def _deadline_in_future(cls, value: datetime | None) -> datetime | None:
        if value is not None and value <= datetime.now(UTC):
            raise ValueError("deadline must be in the future")
        return value


class WorkflowCreateRequest(BaseModel):
    model_config = _FORBID

    prompt: Annotated[str, StringConstraints(min_length=1, max_length=MAX_PROMPT_LENGTH)]
    # SOFTWARE_PROJECT plans a software project with a stack profile (ADR-0048).
    kind: WorkflowKind = WorkflowKind.GENERAL
    settings: WorkflowSettings = WorkflowSettings()

    @field_validator("prompt")
    @classmethod
    def _prompt_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt must not be blank")
        return value


class ChangeRequest(BaseModel):
    """A change to a completed software project (ADR-0059): what should be different."""

    model_config = _FORBID

    prompt: Annotated[str, StringConstraints(min_length=1, max_length=MAX_PROMPT_LENGTH)]

    @field_validator("prompt")
    @classmethod
    def _prompt_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt must not be blank")
        return value


class WorkflowTransitionRequest(BaseModel):
    model_config = _FORBID

    to_status: WorkflowStatus
    revision: int = Field(ge=1)
    reason: Reason | None = None


class RevisionReasonRequest(BaseModel):
    model_config = _FORBID

    revision: int = Field(ge=1)
    reason: Reason | None = None


class AcceptanceCriterion(BaseModel):
    model_config = _FORBID

    id: Slug
    description: Annotated[SafeText, StringConstraints(min_length=1, max_length=2000)]


Title = Annotated[
    SafeText,
    StringConstraints(min_length=1, max_length=300, strip_whitespace=True),
    AfterValidator(not_blank),
]
Description = Annotated[SafeText, StringConstraints(max_length=20_000)]
Skills = Annotated[list[Capability], Field(max_length=20)]
InputReferences = Annotated[
    list[Annotated[str, StringConstraints(min_length=1, max_length=500)]], Field(max_length=50)
]
Criteria = Annotated[list[AcceptanceCriterion], Field(max_length=50)]
Deliverables = Annotated[
    list[
        Annotated[
            SafeText,
            StringConstraints(min_length=1, max_length=2000, strip_whitespace=True),
            AfterValidator(not_blank),
        ]
    ],
    Field(max_length=20),
]
OutputSchema = Annotated[dict[str, Any] | None, AfterValidator(_json_size_limit)]


class TaskCreateRequest(BaseModel):
    model_config = _FORBID

    title: Title
    description: Description = ""
    required_skills: Skills = []
    input_references: InputReferences = []
    expected_output_schema: OutputSchema = None
    acceptance_criteria: Criteria = []
    deliverables: Deliverables = []
    priority: int = Field(default=0, ge=-100, le=100)
    required: bool = True
    depends_on: Annotated[list[uuid.UUID], Field(max_length=50)] = []


class TaskUpdateRequest(BaseModel):
    model_config = _FORBID

    revision: int = Field(ge=1)
    title: Title | None = None
    description: Description | None = None
    required_skills: Skills | None = None
    input_references: InputReferences | None = None
    expected_output_schema: OutputSchema = None
    acceptance_criteria: Criteria | None = None
    deliverables: Deliverables | None = None
    priority: int | None = Field(default=None, ge=-100, le=100)
    required: bool | None = None


class DependencyRequest(BaseModel):
    model_config = _FORBID

    depends_on_task_id: uuid.UUID


class PlanConfirmRequest(BaseModel):
    """Confirms a plan draft into tasks (Step 2.5)."""

    model_config = _FORBID

    revision: int = Field(ge=1)
    # Required when the workflow already has tasks: replace them, or add the draft alongside.
    existing_tasks: Literal["replace", "append"] | None = None
    # Required when the draft has warnings.
    acknowledge_warnings: bool = False


class AssignRequest(BaseModel):
    model_config = _FORBID

    agent_id: uuid.UUID
    revision: int = Field(ge=1)


# --- responses ------------------------------------------------------------------------------


class NextStepResponse(BaseModel):
    """The orchestration graph's latest assessment of a workflow (ADR-0025)."""

    kind: str
    actor: Literal["people", "agents", "platform", "none"]
    summary: str
    task_ids: list[uuid.UUID]
    assessed_at: datetime
    graph_version: str


class WorkflowResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by_user_id: uuid.UUID
    prompt: str
    status: WorkflowStatus
    # Prompt analysis (Step 2.2): validated PromptAnalysis JSON once analysis_status is READY.
    analysis_status: AnalysisStatus
    normalized_requirements: dict[str, Any] | None
    # Plan generation (Step 2.3); drafts are listed at /plan-drafts.
    plan_status: PlanStatus
    # The draft version last confirmed into tasks (Step 2.5).
    confirmed_plan_version: int | None
    # Null until the orchestration graph has assessed the workflow once (ADR-0025).
    next_step: NextStepResponse | None = None
    autonomy_policy: AutonomyPolicy
    budget_limit: Decimal | None
    currency: str
    max_parallel_tasks: int
    allow_dynamic_agent_proposals: bool
    deadline: datetime | None
    revision: int
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    kind: WorkflowKind = WorkflowKind.GENERAL
    # A software project's confirmed ProjectSpec (ADR-0048).
    project_spec: dict[str, Any] | None = None
    # Set while PAUSED (ADR-0036). `pause_note` is a person's text: plain text only.
    pause_reason: PauseReason | None = None
    paused_by_user_id: uuid.UUID | None = None
    paused_at: datetime | None = None
    pause_note: str | None = None
    # Change projects (ADR-0059): the project this one changes and the commit it starts from.
    base_workflow_id: uuid.UUID | None = None
    base_head_sha: str | None = None
    # Server-side "Build it for me" (ADR-0077).
    autopilot_user_id: uuid.UUID | None = None
    autopilot_stop_reason: str | None = None


class TaskResponse(BaseModel):
    id: uuid.UUID
    workflow_id: uuid.UUID
    title: str
    description: str
    required_skills: list[str]
    input_references: list[Any]
    expected_output_schema: dict[str, Any] | None
    acceptance_criteria: list[Any]
    deliverables: list[str]
    priority: int
    required: bool
    removed: bool
    status: TaskStatus
    depends_on: list[uuid.UUID]
    assigned_agent_id: uuid.UUID | None
    assigned_agent_version_id: uuid.UUID | None
    attempt_count: int
    revision: int
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    # Software projects only (ADR-0048).
    file_scope: list[str] = []
    effort_points: int | None = None


class WorkflowEventResponse(BaseModel):
    id: uuid.UUID
    sequence: int
    task_id: uuid.UUID | None
    event_type: WorkflowEventType
    payload: dict[str, Any]
    created_at: datetime


class ToolInvocationResponse(BaseModel):
    """One tool gateway call (ADR-0019). Metadata only: no arguments or output."""

    id: uuid.UUID
    tool_name: str
    status: ToolInvocationStatus
    error_code: str | None
    duration_ms: int
    input_hash: str
    output_reference: str | None
    created_at: datetime


class VerificationCheck(BaseModel):
    name: str
    outcome: Literal["passed", "failed", "skipped"]


class VerificationIssue(BaseModel):
    """A code and the criterion, deliverable or schema location it concerns; never agent text."""

    code: str
    severity: Literal["error", "warning"]
    criterion_id: str | None = None
    deliverable: str | None = None
    location: str | None = None


class VerificationResponse(BaseModel):
    """One verifier's result for one attempt (ADR-0030)."""

    id: uuid.UUID
    task_id: uuid.UUID
    execution_id: uuid.UUID
    verifier: str
    outcome: VerificationOutcome
    checks: list[VerificationCheck]
    issues: list[VerificationIssue]
    # The semantic evaluator's findings (ADR-0031): untrusted model text; NULL for checks.
    findings: dict[str, Any] | None = None
    created_at: datetime


class VerificationList(BaseModel):
    items: list[VerificationResponse]


class ExecutionResponse(BaseModel):
    """One attempt of a task. Error and result text are short, safe summaries."""

    id: uuid.UUID
    task_id: uuid.UUID
    attempt_number: int
    status: ExecutionStatus
    agent_id: uuid.UUID
    agent_version_id: uuid.UUID
    agent_version: int
    started_at: datetime
    completed_at: datetime | None
    error_code: str | None
    error_summary: str | None
    result_summary: str | None
    # The validated AgentSubmission (ADR-0018); its criterion claims are unverified.
    submission: dict[str, Any] | None
    # Tool calls of this attempt, oldest first (ADR-0019).
    tool_invocations: list[ToolInvocationResponse]
    # Platform verification of this attempt's submission, oldest first (ADR-0030).
    verifications: list[VerificationResponse] = []
    # Corrective instructions this attempt was given (ADR-0032): fixed platform sentences.
    rework_instructions: list[str] = []


class ExecutionList(BaseModel):
    items: list[ExecutionResponse]


class SelectionFactor(BaseModel):
    """One selection rule's verdict for a candidate (ADR-0023)."""

    name: str
    outcome: Literal["pass", "fail", "scored", "not_scored"]
    points: float
    detail: str


class AgentSuggestion(BaseModel):
    agent_id: uuid.UUID
    agent_name: str
    agent_version_id: uuid.UUID
    agent_version: int
    eligible: bool
    score: float
    # 1 = best eligible candidate; null for excluded candidates.
    rank: int | None
    factors: list[SelectionFactor]


class AgentSuggestionList(BaseModel):
    rules_version: str
    # Eligible candidates best first, then excluded ones.
    items: list[AgentSuggestion]


class AgentSelectionResponse(BaseModel):
    """The stored rationale of one assignment."""

    id: uuid.UUID
    agent_id: uuid.UUID
    agent_version_id: uuid.UUID
    decided_by_user_id: uuid.UUID | None
    rules_version: str
    eligible: bool
    score: float
    rank: int | None
    top_agent_id: uuid.UUID | None
    candidate_count: int
    factors: list[SelectionFactor]
    created_at: datetime


class AgentSelectionList(BaseModel):
    items: list[AgentSelectionResponse]


class PlanBasisTask(BaseModel):
    """A completed task a replan keeps and may build on (ADR-0033)."""

    key: str
    task_id: uuid.UUID
    title: str


class PlanDraftSummary(BaseModel):
    """A generated plan draft (Step 2.3). The full draft is previewed in Step 2.4."""

    version: int
    task_count: int
    prompt_version: str
    # "replan": the remaining work of a paused or blocked workflow (ADR-0033).
    kind: Literal["plan", "replan"] = "plan"
    basis: list[PlanBasisTask] | None = None
    created_at: datetime


class PlanDraftList(BaseModel):
    items: list[PlanDraftSummary]


class PlanIssueResponse(BaseModel):
    code: str
    severity: Literal["error", "warning"]
    message: str
    task_keys: list[str]


class PlanDraftPreview(PlanDraftSummary):
    """A full plan draft with its DAG validation (Step 2.4). Stages list task keys that can run
    in parallel; warnings reflect the workspace's agents at preview time."""

    plan: dict[str, Any]
    stages: list[list[str]]
    issues: list[PlanIssueResponse]


class EventPage(BaseModel):
    items: list[WorkflowEventResponse]
    # Pass as `after` to continue; null when there are no events yet.
    last_sequence: int | None


class FailedJobResponse(BaseModel):
    """A background job the relay gave up on (ADR-0027). Identifiers and an error type only."""

    id: uuid.UUID
    event_type: str
    workflow_id: uuid.UUID | None
    task_id: uuid.UUID | None
    attempts: int
    # The exception class only (e.g. "ConnectionError"); never the error text.
    error_type: str | None
    created_at: datetime
    failed_at: datetime


class FailedJobList(BaseModel):
    items: list[FailedJobResponse]
