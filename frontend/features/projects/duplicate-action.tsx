import { CopyIcon } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import type { Uuid } from "@/lib/api/types";
import { workspacePath } from "@/lib/navigation";

/** Opens New project with this project's prompt, to build a variation from scratch. */
export function DuplicateAction({ workspaceId, workflowId }: { workspaceId: Uuid; workflowId: Uuid }) {
  return (
    <Button variant="outline" size="sm" asChild>
      <Link href={`${workspacePath(workspaceId, "projects/new")}?from=${encodeURIComponent(workflowId)}`}>
        <CopyIcon data-icon="inline-start" />
        Duplicate
      </Link>
    </Button>
  );
}
