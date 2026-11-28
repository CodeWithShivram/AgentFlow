"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { SparklesIcon, SquareIcon } from "lucide-react";
import { useState } from "react";

import { ConfirmDialog } from "@/components/common/confirm-dialog";
import { Button } from "@/components/ui/button";
import { workflowKeys } from "@/features/workflows/use-workflow";
import { api } from "@/lib/api";
import type { Workflow, WorkflowStatus } from "@/lib/api/types";
import { useActionErrors } from "@/lib/hooks/use-action-errors";
import { useWorkspace } from "@/lib/workspace";

/** Statuses from which "Build it for me" can take a project to RUNNING (ADR-0077). */
export const AUTOPILOT_STATUSES: ReadonlySet<WorkflowStatus> = new Set([
  "PENDING",
  "PLANNING",
  "AWAITING_APPROVAL",
  "READY",
]);

/** Why the server-side autopilot last stopped, for people (fixed codes from the API). */
export const STOP_MESSAGES: Record<string, string> = {
  DONE: "Build it for me started the build.",
  USER: "Build it for me was stopped.",
  QUESTIONS:
    "Build it for me paused: the planner has questions for you. Answer them under Requests, then start it again.",
  PLANNING_FAILED:
    "Build it for me stopped: planning failed. Retry it from Plan & controls.",
  PLAN_ERRORS:
    "Build it for me stopped: the plan has errors. Review it in Plan & controls.",
  STEP_FAILED:
    "Build it for me stopped on an unexpected error. Continue from Plan & controls.",
};

/**
 * Server-side "Build it for me" (ADR-0077): the API plans, confirms the plan (warnings accepted,
 * errors stop it), approves it if you are an admin, and starts the build, acting as you. It keeps
 * going with this page closed; a member's build waits for an admin to approve the plan.
 */
export function BuildForMe({ workflow }: { workflow: Workflow }) {
  const workspace = useWorkspace();
  const queryClient = useQueryClient();
  const errors = useActionErrors();
  const [open, setOpen] = useState(false);
  const update = (updated: Workflow) => {
    queryClient.setQueryData(
      workflowKeys.detail(workspace.id, workflow.id),
      updated,
    );
    void queryClient.invalidateQueries({
      queryKey: workflowKeys.detail(workspace.id, workflow.id),
    });
  };
  const start = useMutation({
    mutationFn: () => api.projects.startAutopilot(workspace.id, workflow.id),
    onSuccess: update,
    onError: (error) => errors.handle(error),
  });
  const stop = useMutation({
    mutationFn: () => api.projects.stopAutopilot(workspace.id, workflow.id),
    onSuccess: update,
    onError: (error) => errors.handle(error),
  });

  if (workflow.autopilot_user_id) {
    return (
      <div className="flex flex-wrap items-center gap-3">
        <p
          className="text-sm text-muted-foreground"
          role="status"
          aria-live="polite"
        >
          <SparklesIcon className="mr-1 inline size-4" aria-hidden />
          Building automatically. You can close this page.
          {workflow.status === "AWAITING_APPROVAL"
            ? " Waiting for an admin to approve the plan."
            : ""}
        </p>
        <Button
          variant="outline"
          size="sm"
          onClick={() => stop.mutate()}
          disabled={stop.isPending}
        >
          <SquareIcon data-icon="inline-start" />
          Stop
        </Button>
      </div>
    );
  }
  const reason = workflow.autopilot_stop_reason;
  return (
    <div className="space-y-2">
      <Button
        size="sm"
        onClick={() => setOpen(true)}
        disabled={start.isPending}
      >
        <SparklesIcon data-icon="inline-start" />
        Build it for me
      </Button>
      {reason && reason !== "DONE" && STOP_MESSAGES[reason] ? (
        <p className="text-sm text-muted-foreground" role="status">
          {STOP_MESSAGES[reason]}
        </p>
      ) : null}
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title="Build this project for you?"
        description="AgentFlow plans the project, confirms the plan (accepting its warnings; errors stop it), approves it if you are an admin, and starts the build. It runs on the server, so you can close this page. If you are not an admin, it waits for an admin to approve the plan."
        confirmLabel="Build it"
        onConfirm={() => {
          setOpen(false);
          start.mutate();
        }}
      />
    </div>
  );
}
