"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { PackageIcon, PlusIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { PageHeader } from "@/components/common/page-header";
import { Pagination } from "@/components/common/pagination";
import { RelativeTime } from "@/components/common/relative-time";
import {
  EmptyState,
  ErrorState,
  ListSkeleton,
} from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { WORKFLOW_STATUSES, type WorkflowStatus } from "@/lib/api/types";
import { humanize } from "@/lib/format";
import { workspacePath } from "@/lib/navigation";
import { useCan, useWorkspace } from "@/lib/workspace";

import { BuildQuality } from "./build-quality";
import { attentionReasons, projectName } from "./phase";

const PAGE_SIZE = 20;

function parseOffset(value: string | null): number {
  const n = Number(value);
  return Number.isInteger(n) && n >= 0 && n <= 100_000 ? n : 0;
}

/** Software projects: workflows of kind SOFTWARE_PROJECT (ADR-0053). */
export function ProjectsListView() {
  const workspace = useWorkspace();
  const canCreate = useCan("MEMBER");
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const offset = parseOffset(params.get("offset"));
  const search = (params.get("q") ?? "").slice(0, 200);
  const statusParam = params.get("status") ?? "";
  const status = (WORKFLOW_STATUSES as readonly string[]).includes(statusParam)
    ? (statusParam as WorkflowStatus)
    : undefined;
  const filters = {
    kind: "SOFTWARE_PROJECT" as const,
    offset,
    limit: PAGE_SIZE,
    ...(search ? { q: search } : {}),
    ...(status ? { status } : {}),
  };

  const query = useQuery({
    queryKey: ["workflows", workspace.id, "list", filters],
    queryFn: () => api.workflows.list(workspace.id, filters),
    placeholderData: keepPreviousData,
  });
  // Why active projects need a person, or have stalled (ADR-0081).
  const attention = useQuery({
    queryKey: ["workflows", workspace.id, "attention"],
    queryFn: () => api.projects.attention(workspace.id),
    refetchInterval: 60_000,
  });

  // Filters live in the URL, so they survive reloads and can be shared; a change starts at page 1.
  const navigate = (changes: Record<string, string | number | undefined>) => {
    const next = new URLSearchParams(params.toString());
    for (const [key, value] of Object.entries(changes)) {
      if (value === undefined || value === "" || value === 0) next.delete(key);
      else next.set(key, String(value));
    }
    const text = next.toString();
    router.replace(text ? `${pathname}?${text}` : pathname, { scroll: false });
  };
  const setOffset = (next: number) => navigate({ offset: next });
  const [draft, setDraft] = useState(search);
  useEffect(() => {
    if (draft.trim() === search) return;
    const timer = setTimeout(
      () => navigate({ q: draft.trim(), offset: undefined }),
      300,
    );
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- navigate is rebuilt each render
  }, [draft, search]);
  const filtered = Boolean(search || status);

  const newButton = canCreate ? (
    <Button asChild>
      <Link href={workspacePath(workspace.id, "projects/new")}>
        <PlusIcon data-icon="inline-start" />
        New project
      </Link>
    </Button>
  ) : null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Projects"
        description="Describe software, approve the plan, watch it being built and download a ZIP."
        actions={newButton}
      />

      <BuildQuality />

      <div className="flex flex-wrap items-end gap-3" role="search">
        <div className="min-w-56 flex-1">
          <label
            htmlFor="project-search"
            className="mb-1 block text-sm font-medium"
          >
            Search
          </label>
          <Input
            id="project-search"
            type="search"
            value={draft}
            maxLength={200}
            placeholder="Words in the prompt or project name"
            onChange={(event) => setDraft(event.target.value)}
          />
        </div>
        <div>
          <label
            htmlFor="project-status"
            className="mb-1 block text-sm font-medium"
          >
            Status
          </label>
          <select
            id="project-status"
            className="h-9 rounded-md border bg-background px-2 text-sm"
            value={status ?? ""}
            onChange={(event) =>
              navigate({
                status: event.target.value || undefined,
                offset: undefined,
              })
            }
          >
            <option value="">Any status</option>
            {WORKFLOW_STATUSES.map((value) => (
              <option key={value} value={value}>
                {humanize(value)}
              </option>
            ))}
          </select>
        </div>
      </div>

      {query.isPending ? (
        <ListSkeleton label="Loading projects" />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.items.length === 0 && filtered ? (
        <EmptyState
          icon={<PackageIcon className="size-8" />}
          title="No matching projects"
          description="No project matches this search and status."
        />
      ) : query.data.items.length === 0 ? (
        <EmptyState
          icon={<PackageIcon className="size-8" />}
          title="No projects yet"
          description={
            canCreate
              ? "Describe the software you want. AgentFlow plans it, builds it with agents and packages it."
              : "Members of this workspace can create projects."
          }
          action={newButton}
        />
      ) : (
        <>
          <div className="rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Project</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="hidden sm:table-cell">
                    Created
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody aria-busy={query.isFetching}>
                {query.data.items.map((w) => (
                  <TableRow key={w.id}>
                    <TableCell className="max-w-[16rem] whitespace-normal sm:max-w-md">
                      <Link
                        href={workspacePath(workspace.id, `projects/${w.id}`)}
                        className="line-clamp-2 font-medium break-words hover:underline"
                      >
                        {projectName(w)}
                      </Link>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge status={w.status} />
                        {attentionReasons(attention.data?.[w.id]).map(
                          (reason) => (
                            <Badge
                              key={reason.code}
                              variant="outline"
                              title={reason.text}
                              className="border-amber-500/60 text-amber-700 dark:text-amber-400"
                            >
                              {reason.label}
                            </Badge>
                          ),
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="hidden sm:table-cell">
                      <RelativeTime value={w.created_at} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <Pagination
            offset={offset}
            limit={PAGE_SIZE}
            total={query.data.total}
            disabled={query.isFetching}
            onChange={setOffset}
          />
        </>
      )}
    </div>
  );
}
