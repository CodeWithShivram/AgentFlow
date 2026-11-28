"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { workflowKeys } from "@/features/workflows/use-workflow";
import { api } from "@/lib/api";
import type { UiFlow, UiStep, Workflow } from "@/lib/api/types";
import { workspacePath } from "@/lib/navigation";
import { useWorkspace } from "@/lib/workspace";

import { projectName } from "./phase";

/** A planned flow step in words, e.g. Fill "Email" with "ada@example.com". */
export function describeStep(step: UiStep): string {
  if (step.action === "click") return `Click "${step.target}"`;
  if (step.action === "fill")
    return `Fill "${step.target}" with "${step.value ?? ""}"`;
  return `See "${step.target}"`;
}

/** The user flows the browser check runs on the finished page (ADR-0062); plan text, plain. */
export function PlannedFlows({ flows }: { flows: UiFlow[] }) {
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        A browser runs these on the finished page; the project is verified only
        if they pass.
      </p>
      <ol className="space-y-3">
        {flows.map((flow, index) => (
          <li
            key={`${flow.name}-${index}`}
            className="rounded-lg border p-3 text-sm"
          >
            <p className="font-medium">{flow.name}</p>
            <ol className="mt-1 list-decimal space-y-0.5 pl-5 text-muted-foreground">
              {flow.steps.map((step, number) => (
                <li key={number}>{describeStep(step)}</li>
              ))}
            </ol>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** The project's place in its chain of changes (ADR-0059): what it changes and what changed it. */
export function ProjectVersions({ workflow }: { workflow: Workflow }) {
  const workspace = useWorkspace();
  const newer = useQuery({
    queryKey: [...workflowKeys.detail(workspace.id, workflow.id), "changes"],
    queryFn: () =>
      api.workflows.list(workspace.id, {
        kind: "SOFTWARE_PROJECT",
        base_workflow_id: workflow.id,
        limit: 50,
      }),
  });
  const changes = newer.data?.items ?? [];
  if (!workflow.base_workflow_id && changes.length === 0) return null;
  return (
    <Card role="region" aria-label="Versions">
      <CardHeader>
        <CardTitle>
          <h2>Versions</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-2 text-sm">
        {workflow.base_workflow_id ? (
          <p>
            Changes{" "}
            <Link
              className="underline"
              href={workspacePath(
                workspace.id,
                `projects/${workflow.base_workflow_id}`,
              )}
            >
              the previous version
            </Link>
            {workflow.base_head_sha ? (
              <>
                {" "}
                at commit <code>{workflow.base_head_sha.slice(0, 10)}</code>
              </>
            ) : null}
            .
          </p>
        ) : null}
        {changes.length > 0 ? (
          <div>
            <p className="text-muted-foreground">
              Newer versions built from this one:
            </p>
            <ul className="mt-1 list-disc space-y-0.5 pl-5">
              {changes.map((change) => (
                <li key={change.id}>
                  <Link
                    className="underline"
                    href={workspacePath(workspace.id, `projects/${change.id}`)}
                  >
                    {change.prompt.length > 80
                      ? `${change.prompt.slice(0, 80)}…`
                      : change.prompt}
                  </Link>{" "}
                  <span className="text-muted-foreground">
                    ({projectName(change)}, {change.status.toLowerCase()})
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
