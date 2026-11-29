"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLinkIcon, PlayIcon, SquareIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { ProjectPreview, Uuid, WorkflowStatus } from "@/lib/api/types";
import { useActionErrors } from "@/lib/hooks/use-action-errors";
import { useWorkspace } from "@/lib/workspace";

/** Stack profiles with a browser UI: planned flows and live previews (ADR-0078, ADR-0079). */
export const BROWSER_PROFILES: ReadonlySet<string> = new Set([
  "python-3.12-web",
  "node-24-react",
]);

/** Statuses in which a web project can be previewed (ADR-0078): its build has stopped. */
export const PREVIEW_STATUSES: ReadonlySet<WorkflowStatus> = new Set([
  "COMPLETED",
  "BLOCKED",
  "PAUSED",
]);

/** Why a preview failed, for people (fixed codes from the worker). */
export const PREVIEW_ERRORS: Record<string, string> = {
  NO_WEB_APP:
    "The project has no web app to run (src/<package>/main.py, or index.html for React).",
  APP_DID_NOT_START:
    "The app did not start within 45 seconds. Re-run the checks to see why.",
  WORKSPACE_MISSING: "The project's files are not available any more.",
  DOCKER_UNAVAILABLE: "Docker is not running on the AgentFlow machine.",
  IMAGE_MISSING:
    "The web sandbox image is missing (scripts/sandbox.ps1 build).",
  PREVIEW_START_FAILED: "The preview could not be started. Try again.",
};

const previewKey = (workspaceId: Uuid, workflowId: Uuid) =>
  ["workspaces", workspaceId, "workflows", workflowId, "preview"] as const;

function minutesLeft(preview: ProjectPreview, now: number): number {
  return Math.max(
    0,
    Math.ceil((new Date(preview.expires_at).getTime() - now) / 60_000),
  );
}

/**
 * Live preview (ADR-0078): runs the generated web app on the AgentFlow machine, cut off from the
 * internet and the host, so you can click around it. It stops by itself after 15 minutes.
 */
export function LivePreview({
  workflowId,
  canStart,
}: {
  workflowId: Uuid;
  canStart: boolean;
}) {
  const workspace = useWorkspace();
  const queryClient = useQueryClient();
  const errors = useActionErrors();
  const key = previewKey(workspace.id, workflowId);
  const preview = useQuery({
    queryKey: key,
    queryFn: () => api.projects.preview(workspace.id, workflowId),
    // Fast while it starts; slower while it runs, to notice when it expires.
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "STARTING"
        ? 2_000
        : status === "RUNNING"
          ? 30_000
          : false;
    },
  });
  const onChange = (data: ProjectPreview | null) => {
    queryClient.setQueryData(key, data);
  };
  const start = useMutation({
    mutationFn: () => api.projects.startPreview(workspace.id, workflowId),
    onSuccess: onChange,
    onError: (error) => errors.handle(error),
  });
  const stop = useMutation({
    mutationFn: () => api.projects.stopPreview(workspace.id, workflowId),
    onSuccess: onChange,
    onError: (error) => errors.handle(error),
  });

  const current = preview.data ?? null;
  if (current?.status === "STARTING") {
    return (
      <p
        className="text-sm text-muted-foreground"
        role="status"
        aria-live="polite"
      >
        Starting the app… this takes up to a minute.
      </p>
    );
  }
  if (current?.status === "RUNNING" && current.url) {
    return (
      <div className="flex flex-wrap items-center gap-3">
        <Button asChild size="sm">
          <a href={current.url} target="_blank" rel="noopener noreferrer">
            <ExternalLinkIcon data-icon="inline-start" />
            Open the app
          </a>
        </Button>
        {canStart ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => stop.mutate()}
            disabled={stop.isPending}
          >
            <SquareIcon data-icon="inline-start" />
            Stop
          </Button>
        ) : null}
        <p className="text-sm text-muted-foreground" role="status">
          Running at {current.url}. Stops by itself in about{" "}
          {minutesLeft(current, preview.dataUpdatedAt)} min.
        </p>
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <p className="text-sm text-muted-foreground">
        Run the app on this machine and try it in your browser. It has no
        internet access and stops by itself after 15 minutes.
      </p>
      {current?.status === "FAILED" ? (
        <p className="text-sm text-destructive" role="status">
          {PREVIEW_ERRORS[current.error_code ?? ""] ??
            "The preview could not be started."}
        </p>
      ) : null}
      {canStart ? (
        <Button
          size="sm"
          onClick={() => start.mutate()}
          disabled={start.isPending}
        >
          <PlayIcon data-icon="inline-start" />
          Start live preview
        </Button>
      ) : null}
    </div>
  );
}
