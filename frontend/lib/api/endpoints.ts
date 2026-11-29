// Typed wrappers for every API endpoint the frontend uses. Paths and payloads follow
// backend/app/api/v1; nothing here invents fields.

import type { ApiClient } from "./client";
import type {
  AcceptedMembership,
  AnalyticsGroupBy,
  AnalyticsOverview,
  CostBreakdown,
  TokenBreakdown,
  Agent,
  AgentCatalog,
  AgentSuggestionList,
  ApprovalDecision,
  FailedJob,
  Intervention,
  InterventionStatus,
  AgentInput,
  AgentStatus,
  AgentUpdate,
  AgentVersion,
  EventPage,
  Execution,
  InvitableRole,
  InvitationCreated,
  Me,
  Member,
  Page,
  PlanDraftPreview,
  PlanDraftSummary,
  Proposal,
  ProposalInput,
  ProposalStatus,
  IntegrationRun,
  ProjectPackage,
  ProjectPreview,
  ModelKey,
  ModelKeyChange,
  ModelKeyInput,
  ModelKeys,
  BuildQualityReport,
  ProjectProgress,
  SessionInfo,
  Task,
  TaskInput,
  TaskUpdate,
  Uuid,
  Workflow,
  WorkflowInput,
  WorkflowKind,
  WorkflowCosts,
  WorkflowReport,
  WorkflowStatus,
  Workspace,
  WorkspaceMetrics,
  UiFlow,
} from "./types";

export interface PageQuery {
  limit?: number;
  offset?: number;
}

const enc = encodeURIComponent;

export function createEndpoints(client: ApiClient) {
  const ws = (workspaceId: Uuid) => `/workspaces/${enc(workspaceId)}`;
  const wf = (workspaceId: Uuid, workflowId: Uuid) =>
    `${ws(workspaceId)}/workflows/${enc(workflowId)}`;
  const task = (workspaceId: Uuid, workflowId: Uuid, taskId: Uuid) =>
    `${wf(workspaceId, workflowId)}/tasks/${enc(taskId)}`;
  const agent = (workspaceId: Uuid, agentId: Uuid) =>
    `${ws(workspaceId)}/agents/${enc(agentId)}`;

  return {
    auth: {
      // Credentials are wrong or missing on these; never try to refresh.
      register: (body: {
        email: string;
        password: string;
        workspace_name?: string;
      }) =>
        client.post<SessionInfo>("/auth/register", body, {
          refreshOnAuthFailure: false,
        }),
      login: (body: { email: string; password: string }) =>
        client.post<SessionInfo>("/auth/login", body, {
          refreshOnAuthFailure: false,
        }),
      logout: () =>
        client.post<void>("/auth/logout", undefined, {
          refreshOnAuthFailure: false,
        }),
      me: () => client.get<Me>("/auth/me"),
    },

    /** Workspace model keys (ADR-0082), admins only. Keys go in, never out. */
    modelKeys: {
      list: (workspaceId: Uuid) =>
        client.get<ModelKeys>(`${ws(workspaceId)}/model-keys`),
      create: (workspaceId: Uuid, input: ModelKeyInput) =>
        client.post<ModelKey>(`${ws(workspaceId)}/model-keys`, input),
      update: (workspaceId: Uuid, keyId: Uuid, change: ModelKeyChange) =>
        client.patch<ModelKey>(
          `${ws(workspaceId)}/model-keys/${enc(keyId)}`,
          change,
        ),
      reorder: (workspaceId: Uuid, ids: Uuid[]) =>
        client.post<ModelKey[]>(`${ws(workspaceId)}/model-keys/order`, { ids }),
      test: (workspaceId: Uuid, keyId: Uuid) =>
        client.post<ModelKey>(
          `${ws(workspaceId)}/model-keys/${enc(keyId)}/test`,
        ),
      remove: (workspaceId: Uuid, keyId: Uuid) =>
        client.delete<void>(`${ws(workspaceId)}/model-keys/${enc(keyId)}`),
    },
    workspaces: {
      list: (query: PageQuery = {}) =>
        client.get<Page<Workspace>>("/workspaces", { query: { ...query } }),
      get: (workspaceId: Uuid) => client.get<Workspace>(ws(workspaceId)),
      members: (workspaceId: Uuid, query: PageQuery = {}) =>
        client.get<Page<Member>>(`${ws(workspaceId)}/members`, {
          query: { ...query },
        }),
      invite: (
        workspaceId: Uuid,
        body: { email: string; role: InvitableRole },
      ) =>
        client.post<InvitationCreated>(`${ws(workspaceId)}/invitations`, body),
      acceptInvitation: (token: string) =>
        client.post<AcceptedMembership>("/invitations/accept", { token }),
    },

    agents: {
      catalog: () => client.get<AgentCatalog>("/agent-catalog"),
      list: (
        workspaceId: Uuid,
        query: PageQuery & { status?: AgentStatus } = {},
      ) =>
        client.get<Page<Agent>>(`${ws(workspaceId)}/agents`, {
          query: { ...query },
        }),
      get: (workspaceId: Uuid, agentId: Uuid) =>
        client.get<Agent>(agent(workspaceId, agentId)),
      create: (workspaceId: Uuid, body: AgentInput) =>
        client.post<Agent>(`${ws(workspaceId)}/agents`, body),
      update: (workspaceId: Uuid, agentId: Uuid, body: AgentUpdate) =>
        client.patch<Agent>(agent(workspaceId, agentId), body),
      publish: (workspaceId: Uuid, agentId: Uuid, revision: number) =>
        client.post<AgentVersion>(`${agent(workspaceId, agentId)}/publish`, {
          revision,
        }),
      activate: (workspaceId: Uuid, agentId: Uuid, revision: number) =>
        client.post<Agent>(`${agent(workspaceId, agentId)}/activate`, {
          revision,
        }),
      deactivate: (workspaceId: Uuid, agentId: Uuid, revision: number) =>
        client.post<Agent>(`${agent(workspaceId, agentId)}/deactivate`, {
          revision,
        }),
      versions: (workspaceId: Uuid, agentId: Uuid, query: PageQuery = {}) =>
        client.get<Page<AgentVersion>>(
          `${agent(workspaceId, agentId)}/versions`,
          {
            query: { ...query },
          },
        ),
    },

    proposals: {
      list: (
        workspaceId: Uuid,
        query: PageQuery & { status?: ProposalStatus } = {},
      ) =>
        client.get<Page<Proposal>>(`${ws(workspaceId)}/agent-proposals`, {
          query: { ...query },
        }),
      submit: (workspaceId: Uuid, body: ProposalInput) =>
        client.post<Proposal>(`${ws(workspaceId)}/agent-proposals`, body),
      approve: (workspaceId: Uuid, proposalId: Uuid, note: string) =>
        client.post<Proposal>(
          `${ws(workspaceId)}/agent-proposals/${enc(proposalId)}/approve`,
          {
            note,
          },
        ),
      reject: (workspaceId: Uuid, proposalId: Uuid, note: string) =>
        client.post<Proposal>(
          `${ws(workspaceId)}/agent-proposals/${enc(proposalId)}/reject`,
          {
            note,
          },
        ),
    },

    workflows: {
      list: (
        workspaceId: Uuid,
        query: PageQuery & {
          status?: WorkflowStatus;
          kind?: WorkflowKind;
          base_workflow_id?: Uuid;
          /** Words in the prompt or project name (Step 9.28). */
          q?: string;
        } = {},
      ) =>
        client.get<Page<Workflow>>(`${ws(workspaceId)}/workflows`, {
          query: { ...query },
        }),
      get: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<Workflow>(wf(workspaceId, workflowId)),
      /** `idempotencyKey` must stay the same when the same submission is retried. */
      create: (
        workspaceId: Uuid,
        body: WorkflowInput,
        idempotencyKey: string,
      ) =>
        client.post<Workflow>(`${ws(workspaceId)}/workflows`, body, {
          headers: { "Idempotency-Key": idempotencyKey },
        }),
      /** Starts a change project for a completed software project (ADR-0059). */
      createChange: (
        workspaceId: Uuid,
        baseId: Uuid,
        body: { prompt: string },
        idempotencyKey: string,
      ) =>
        client.post<Workflow>(`${wf(workspaceId, baseId)}/changes`, body, {
          headers: { "Idempotency-Key": idempotencyKey },
        }),
      transition: (
        workspaceId: Uuid,
        workflowId: Uuid,
        /** `reason` is kept as the pause note when pausing (ADR-0036). */
        body: { to_status: WorkflowStatus; revision: number; reason?: string },
      ) =>
        client.post<Workflow>(
          `${wf(workspaceId, workflowId)}/transitions`,
          body,
        ),
      /** Deletes a finished, cancelled or never-started workflow (ADMIN, ADR-0058). */
      remove: (workspaceId: Uuid, workflowId: Uuid, revision: number) =>
        client.delete<void>(wf(workspaceId, workflowId), {
          query: { revision },
        }),
      /** Requests the prompt analysis again after it failed; it runs in a worker. */
      retryAnalysis: (workspaceId: Uuid, workflowId: Uuid) =>
        client.post<Workflow>(`${wf(workspaceId, workflowId)}/analysis`),
      planDrafts: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<{ items: PlanDraftSummary[] }>(
          `${wf(workspaceId, workflowId)}/plan-drafts`,
        ),
      planDraft: (workspaceId: Uuid, workflowId: Uuid, version: number) =>
        client.get<PlanDraftPreview>(
          `${wf(workspaceId, workflowId)}/plan-drafts/${version}`,
        ),
      /** The execution report, composed from stored records (ADR-0042). */
      report: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<WorkflowReport>(`${wf(workspaceId, workflowId)}/report`),
      /** The workflow's model calls, costs by basis, budget and reconciliation (ADR-0040). */
      costs: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<WorkflowCosts>(`${wf(workspaceId, workflowId)}/costs`),
      /** Background jobs of the workflow the platform gave up on (Step 4.3). */
      failedJobs: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<{ items: FailedJob[] }>(
          `${wf(workspaceId, workflowId)}/failed-jobs`,
        ),
      /** Requeues a failed job (ADMIN). */
      retryFailedJob: (workspaceId: Uuid, workflowId: Uuid, jobId: Uuid) =>
        client.post<FailedJob>(
          `${wf(workspaceId, workflowId)}/failed-jobs/${jobId}/retry`,
        ),
      /** Turns a plan draft into the workflow's tasks (Step 2.5). */
      confirmPlanDraft: (
        workspaceId: Uuid,
        workflowId: Uuid,
        version: number,
        body: {
          revision: number;
          existing_tasks?: "replace" | "append";
          acknowledge_warnings: boolean;
        },
      ) =>
        client.post<Workflow>(
          `${wf(workspaceId, workflowId)}/plan-drafts/${version}/confirm`,
          body,
        ),
      /** Requests a draft of the remaining work of a paused or blocked workflow (ADR-0033). */
      requestReplan: (workspaceId: Uuid, workflowId: Uuid) =>
        client.post<Workflow>(`${wf(workspaceId, workflowId)}/replan`),
      /** Requests a new plan draft from the current analysis; it runs in a worker. */
      regeneratePlan: (workspaceId: Uuid, workflowId: Uuid) =>
        client.post<Workflow>(`${wf(workspaceId, workflowId)}/plan-drafts`),
      start: (workspaceId: Uuid, workflowId: Uuid, revision: number) =>
        client.post<Workflow>(`${wf(workspaceId, workflowId)}/start`, {
          revision,
        }),
      cancel: (
        workspaceId: Uuid,
        workflowId: Uuid,
        revision: number,
        reason?: string,
      ) =>
        client.post<Workflow>(`${wf(workspaceId, workflowId)}/cancel`, {
          revision,
          reason,
        }),
      events: (
        workspaceId: Uuid,
        workflowId: Uuid,
        query: { after?: number; limit?: number } = {},
      ) =>
        client.get<EventPage>(`${wf(workspaceId, workflowId)}/events`, {
          query: { ...query },
        }),
    },

    /** Software projects (ADR-0051, ADR-0052, ADR-0053). */
    projects: {
      /** Phase, weighted verified progress and a time-remaining range. */
      progress: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<ProjectProgress>(`${wf(workspaceId, workflowId)}/progress`),
      /** Integration gate runs, newest first. */
      integrations: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<IntegrationRun[]>(
          `${wf(workspaceId, workflowId)}/integrations`,
        ),
      /** Packaging attempts, newest first. */
      packages: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<ProjectPackage[]>(`${wf(workspaceId, workflowId)}/packages`),
      /** Queues a package of the current state (ADMIN); PARTIAL unless it passed integration. */
      requestPackage: (workspaceId: Uuid, workflowId: Uuid) =>
        client.post<void>(`${wf(workspaceId, workflowId)}/packages`),
      /** Live preview of a web project (ADR-0078): the latest one, start, stop. */
      preview: (workspaceId: Uuid, workflowId: Uuid) =>
        client.get<ProjectPreview | null>(
          `${wf(workspaceId, workflowId)}/preview`,
        ),
      startPreview: (workspaceId: Uuid, workflowId: Uuid) =>
        client.post<ProjectPreview>(`${wf(workspaceId, workflowId)}/preview`),
      stopPreview: (workspaceId: Uuid, workflowId: Uuid) =>
        client.delete<ProjectPreview | null>(
          `${wf(workspaceId, workflowId)}/preview`,
        ),
      /** Why active projects need a person, or have stalled: {project id: codes} (ADR-0081). */
      attention: (workspaceId: Uuid) =>
        client.get<Record<Uuid, string[]>>(
          `/workspaces/${enc(workspaceId)}/workflows/attention`,
        ),
      /** Server-side "Build it for me" (ADR-0077): start and stop. */
      startAutopilot: (workspaceId: Uuid, workflowId: Uuid) =>
        client.post<Workflow>(`${wf(workspaceId, workflowId)}/autopilot`),
      stopAutopilot: (workspaceId: Uuid, workflowId: Uuid) =>
        client.delete<Workflow>(`${wf(workspaceId, workflowId)}/autopilot`),
      /** Replaces a web project's planned user flows (ADR-0070); returns the workflow. */
      updateFlows: (
        workspaceId: Uuid,
        workflowId: Uuid,
        flows: UiFlow[],
        revision: number,
      ) =>
        client.patch<Workflow>(`${wf(workspaceId, workflowId)}/ui-flows`, {
          flows,
          revision,
        }),
      /** Re-runs a completed project's checks; never changes its status (ADR-0068). */
      recheck: (workspaceId: Uuid, workflowId: Uuid) =>
        client.post<void>(
          `${wf(workspaceId, workflowId)}/integrations/recheck`,
        ),
      /**
       * The download URL of a stored artifact. Used as a plain link: the browser downloads the
       * attachment itself with the session cookie, and the file never passes through JS memory.
       */
      artifactDownloadUrl: (
        workspaceId: Uuid,
        workflowId: Uuid,
        artifactId: Uuid,
      ) =>
        client.urlFor(
          `${wf(workspaceId, workflowId)}/artifacts/${enc(artifactId)}/download`,
        ),
    },

    /** Requests that need a person (ADR-0035). */
    interventions: {
      list: (
        workspaceId: Uuid,
        query: PageQuery & {
          status?: InterventionStatus;
          workflow_id?: Uuid;
        } = {},
      ) =>
        client.get<Page<Intervention>>(`${ws(workspaceId)}/interventions`, {
          query: { ...query },
        }),
      /** Answers a clarification (MEMBER); the answer reaches the next plan or replan draft. */
      answer: (workspaceId: Uuid, interventionId: Uuid, answer: string) =>
        client.post<Intervention>(
          `${ws(workspaceId)}/interventions/${enc(interventionId)}/answer`,
          { answer },
        ),
      approve: (workspaceId: Uuid, interventionId: Uuid) =>
        client.post<Intervention>(
          `${ws(workspaceId)}/interventions/${enc(interventionId)}/approve`,
        ),
      /** `then: "stop"` escalates an agent's task instead of retrying; the note is for people only. */
      reject: (
        workspaceId: Uuid,
        interventionId: Uuid,
        body: { then?: "retry" | "stop"; note?: string } = {},
      ) =>
        client.post<Intervention>(
          `${ws(workspaceId)}/interventions/${enc(interventionId)}/reject`,
          body,
        ),
    },

    /** Usage and cost analytics from stored usage records (ADR-0041). */
    analytics: {
      /** First-time passes and fix rounds per stack (ADR-0083). */
      builds: (workspaceId: Uuid, days: number) =>
        client.get<BuildQualityReport>(`${ws(workspaceId)}/analytics/builds`, {
          query: { days },
        }),
      overview: (workspaceId: Uuid, range: { from: string; to: string }) =>
        client.get<AnalyticsOverview>(`${ws(workspaceId)}/analytics/overview`, {
          query: { ...range },
        }),
      costs: (
        workspaceId: Uuid,
        query: {
          group_by: AnalyticsGroupBy;
          from: string;
          to: string;
          workflow_id?: Uuid;
          limit?: number;
        },
      ) =>
        client.get<CostBreakdown>(`${ws(workspaceId)}/analytics/costs`, {
          query: { ...query },
        }),
      /** Calls and tokens per group; `tz` cuts days for group_by "day" (ADR-0045). */
      tokens: (
        workspaceId: Uuid,
        query: {
          group_by: AnalyticsGroupBy;
          from: string;
          to: string;
          tz?: string;
          limit?: number;
        },
      ) =>
        client.get<TokenBreakdown>(`${ws(workspaceId)}/analytics/tokens`, {
          query: { ...query },
        }),
      /** Latency, retry and failure metrics (ADR-0043). */
      metrics: (workspaceId: Uuid, range: { from: string; to: string }) =>
        client.get<WorkspaceMetrics>(`${ws(workspaceId)}/analytics/metrics`, {
          query: { ...range },
        }),
    },

    /** The workspace's approval decisions, newest first (ADMIN, ADR-0038). */
    approvals: {
      list: (
        workspaceId: Uuid,
        query: PageQuery & { workflow_id?: Uuid } = {},
      ) =>
        client.get<Page<ApprovalDecision>>(`${ws(workspaceId)}/approvals`, {
          query: { ...query },
        }),
    },

    tasks: {
      list: (workspaceId: Uuid, workflowId: Uuid, query: PageQuery = {}) =>
        client.get<Page<Task>>(`${wf(workspaceId, workflowId)}/tasks`, {
          query: { ...query },
        }),
      create: (workspaceId: Uuid, workflowId: Uuid, body: TaskInput) =>
        client.post<Task>(`${wf(workspaceId, workflowId)}/tasks`, body),
      update: (
        workspaceId: Uuid,
        workflowId: Uuid,
        taskId: Uuid,
        body: TaskUpdate,
      ) => client.patch<Task>(task(workspaceId, workflowId, taskId), body),
      remove: (
        workspaceId: Uuid,
        workflowId: Uuid,
        taskId: Uuid,
        revision: number,
      ) =>
        client.delete<void>(task(workspaceId, workflowId, taskId), {
          query: { revision },
        }),
      addDependency: (
        workspaceId: Uuid,
        workflowId: Uuid,
        taskId: Uuid,
        dependsOn: Uuid,
      ) =>
        client.post<Task>(
          `${task(workspaceId, workflowId, taskId)}/dependencies`,
          {
            depends_on_task_id: dependsOn,
          },
        ),
      removeDependency: (
        workspaceId: Uuid,
        workflowId: Uuid,
        taskId: Uuid,
        dependsOn: Uuid,
      ) =>
        client.delete<void>(
          `${task(workspaceId, workflowId, taskId)}/dependencies/${enc(dependsOn)}`,
        ),
      assign: (
        workspaceId: Uuid,
        workflowId: Uuid,
        taskId: Uuid,
        agentId: Uuid,
        revision: number,
      ) =>
        client.post<Task>(`${task(workspaceId, workflowId, taskId)}/assign`, {
          agent_id: agentId,
          revision,
        }),
      cancel: (
        workspaceId: Uuid,
        workflowId: Uuid,
        taskId: Uuid,
        revision: number,
        reason?: string,
      ) =>
        client.post<Task>(`${task(workspaceId, workflowId, taskId)}/cancel`, {
          revision,
          reason,
        }),
      executions: (workspaceId: Uuid, workflowId: Uuid, taskId: Uuid) =>
        client.get<{ items: Execution[] }>(
          `${task(workspaceId, workflowId, taskId)}/executions`,
        ),
      /** Active agents ranked for the task by the selection rules, with reasons (Step 3.6). */
      agentSuggestions: (workspaceId: Uuid, workflowId: Uuid, taskId: Uuid) =>
        client.get<AgentSuggestionList>(
          `${task(workspaceId, workflowId, taskId)}/agent-suggestions`,
        ),
    },
  };
}

export type Endpoints = ReturnType<typeof createEndpoints>;
