"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { PencilIcon, PlusIcon, Trash2Icon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { workflowKeys } from "@/features/workflows/use-workflow";
import { api } from "@/lib/api";
import type { UiFlow, UiStep, Workflow, WorkflowStatus } from "@/lib/api/types";
import { useActionErrors } from "@/lib/hooks/use-action-errors";
import { useWorkspace } from "@/lib/workspace";

import { PlannedFlows } from "./project-extras";

/** When people may edit the planned flows (ADR-0070): before the build runs, or while it is
 * paused or blocked (resuming then re-runs the checks with the edited flows). */
export const FLOWS_EDITABLE: ReadonlySet<WorkflowStatus> = new Set([
  "PLANNING",
  "AWAITING_APPROVAL",
  "READY",
  "PAUSED",
  "BLOCKED",
]);
export const MAX_FLOWS = 3;
export const MAX_STEPS = 10;

const ACTIONS: { value: UiStep["action"]; label: string }[] = [
  { value: "click", label: "Click" },
  { value: "fill", label: "Fill" },
  { value: "expect_text", label: "See text" },
];

/** Steps without empty targets, values only on fill steps: what the API accepts. */
export function cleanFlows(flows: UiFlow[]): UiFlow[] {
  return flows
    .map((flow) => ({
      name: flow.name.trim(),
      steps: flow.steps
        .filter((step) => step.target.trim())
        .map((step) =>
          step.action === "fill"
            ? {
                action: step.action,
                target: step.target.trim(),
                value: (step.value ?? "").trim(),
              }
            : { action: step.action, target: step.target.trim() },
        ),
    }))
    .filter((flow) => flow.name && flow.steps.length > 0);
}

/** The planned flows, editable by members while FLOWS_EDITABLE. */
export function EditablePlannedFlows({
  workflow,
  canEdit,
}: {
  workflow: Workflow;
  canEdit: boolean;
}) {
  const workspace = useWorkspace();
  const queryClient = useQueryClient();
  const errors = useActionErrors();
  const saved = workflow.project_spec?.ui_flows ?? [];
  const [draft, setDraft] = useState<UiFlow[] | null>(null);
  const editable = canEdit && FLOWS_EDITABLE.has(workflow.status);

  const save = useMutation({
    mutationFn: (flows: UiFlow[]) =>
      api.projects.updateFlows(
        workspace.id,
        workflow.id,
        flows,
        workflow.revision,
      ),
    onSuccess: (updated) => {
      queryClient.setQueryData(
        workflowKeys.detail(workspace.id, workflow.id),
        updated,
      );
      setDraft(null);
      toast.success(
        "Flows saved. The browser check uses them on the next integration run.",
      );
    },
    onError: (error) => errors.handle(error),
  });

  if (draft === null) {
    return (
      <div className="space-y-3">
        {saved.length > 0 ? (
          <PlannedFlows flows={saved} />
        ) : (
          <p className="text-sm text-muted-foreground">
            No user flows yet. Add one so a browser checks the main journey.
          </p>
        )}
        {editable ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => setDraft(structuredClone(saved))}
          >
            <PencilIcon data-icon="inline-start" />
            Edit flows
          </Button>
        ) : null}
      </div>
    );
  }

  const update = (index: number, flow: UiFlow) =>
    setDraft(draft.map((f, i) => (i === index ? flow : f)));
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(cleanFlows(draft));
      }}
    >
      {draft.map((flow, index) => (
        <fieldset key={index} className="space-y-2 rounded-lg border p-3">
          <legend className="px-1 text-sm font-medium">Flow {index + 1}</legend>
          <div className="flex gap-2">
            <Input
              aria-label={`Flow ${index + 1} name`}
              value={flow.name}
              maxLength={200}
              placeholder="For example: Buy a product"
              onChange={(e) => update(index, { ...flow, name: e.target.value })}
            />
            <Button
              type="button"
              variant="ghost"
              size="sm"
              aria-label={`Remove flow ${index + 1}`}
              onClick={() => setDraft(draft.filter((_, i) => i !== index))}
            >
              <Trash2Icon />
            </Button>
          </div>
          <ol className="space-y-2">
            {flow.steps.map((step, number) => {
              const setStep = (next: UiStep) =>
                update(index, {
                  ...flow,
                  steps: flow.steps.map((s, n) => (n === number ? next : s)),
                });
              const label = `Flow ${index + 1} step ${number + 1}`;
              return (
                <li key={number} className="flex flex-wrap items-center gap-2">
                  <select
                    aria-label={`${label} action`}
                    className="h-9 rounded-md border bg-background px-2 text-sm"
                    value={step.action}
                    onChange={(e) =>
                      setStep({
                        ...step,
                        action: e.target.value as UiStep["action"],
                      })
                    }
                  >
                    {ACTIONS.map((action) => (
                      <option key={action.value} value={action.value}>
                        {action.label}
                      </option>
                    ))}
                  </select>
                  <Input
                    aria-label={`${label} target`}
                    className="min-w-40 flex-1"
                    value={step.target}
                    maxLength={200}
                    placeholder={
                      step.action === "fill"
                        ? "Field label"
                        : step.action === "click"
                          ? "Button or link"
                          : "Visible text"
                    }
                    onChange={(e) =>
                      setStep({ ...step, target: e.target.value })
                    }
                  />
                  {step.action === "fill" ? (
                    <Input
                      aria-label={`${label} value`}
                      className="min-w-32 flex-1"
                      value={step.value ?? ""}
                      maxLength={200}
                      placeholder="Value"
                      onChange={(e) =>
                        setStep({ ...step, value: e.target.value })
                      }
                    />
                  ) : null}
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    aria-label={`Remove ${label.toLowerCase()}`}
                    onClick={() =>
                      update(index, {
                        ...flow,
                        steps: flow.steps.filter((_, n) => n !== number),
                      })
                    }
                  >
                    <Trash2Icon />
                  </Button>
                </li>
              );
            })}
          </ol>
          {flow.steps.length < MAX_STEPS ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() =>
                update(index, {
                  ...flow,
                  steps: [...flow.steps, { action: "click", target: "" }],
                })
              }
            >
              <PlusIcon data-icon="inline-start" />
              Add step
            </Button>
          ) : null}
        </fieldset>
      ))}
      <div className="flex flex-wrap gap-2">
        {draft.length < MAX_FLOWS ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() =>
              setDraft([
                ...draft,
                { name: "", steps: [{ action: "click", target: "" }] },
              ])
            }
          >
            <PlusIcon data-icon="inline-start" />
            Add flow
          </Button>
        ) : null}
        <Button type="submit" size="sm" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save flows"}
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => setDraft(null)}
          disabled={save.isPending}
        >
          Cancel
        </Button>
      </div>
    </form>
  );
}
