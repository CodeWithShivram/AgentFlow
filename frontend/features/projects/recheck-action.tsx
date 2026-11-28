"use client";

import { useMutation } from "@tanstack/react-query";
import { RotateCwIcon } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Uuid } from "@/lib/api/types";
import { useActionErrors } from "@/lib/hooks/use-action-errors";
import { useWorkspace } from "@/lib/workspace";

/**
 * Re-runs a completed project's checks with the current check rules (ADR-0068). The run appears
 * under Integration as a re-check; the project's status and downloads never change.
 */
export function RecheckAction({ workflowId, onRequested }: { workflowId: Uuid; onRequested(): void }) {
  const workspace = useWorkspace();
  const errors = useActionErrors();
  const request = useMutation({
    mutationFn: () => api.projects.recheck(workspace.id, workflowId),
    onSuccess: () => {
      toast.success("Checks queued. The re-check appears under Integration.");
      onRequested();
    },
    onError: (error) => errors.handle(error),
  });
  return (
    <Button variant="outline" size="sm" onClick={() => request.mutate()} disabled={request.isPending}>
      <RotateCwIcon data-icon="inline-start" />
      Re-run checks
    </Button>
  );
}
