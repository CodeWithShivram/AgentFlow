import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { IntegrationRun, Workflow } from "@/lib/api/types";
import { createQueryClient } from "@/lib/query-client";
import { WorkspaceProvider } from "@/lib/workspace";

import { verifiedSummary } from "./integration-runs";
import { describeStep, PlannedFlows, ProjectVersions } from "./project-extras";

afterEach(() => vi.unstubAllGlobals());

function run(changes: Partial<IntegrationRun>): IntegrationRun {
  return {
    id: "i-1",
    workflow_id: "wf-1",
    head_sha: "abcdef1234567890",
    stack_profile: "python-3.12-web",
    status: "PASSED",
    checks: [
      { name: "compile", outcome: "passed" },
      { name: "tests", outcome: "passed" },
      { name: "web", outcome: "passed" },
      { name: "ui", outcome: "passed", ui_flows: 2 },
    ],
    error_code: null,
    created_at: "2026-11-28T10:00:00Z",
    finished_at: "2026-11-28T10:01:00Z",
    ...changes,
  };
}

describe("verifiedSummary", () => {
  it("says what a passed run verified, and nothing for other runs", () => {
    expect(verifiedSummary(run({}))).toBe(
      "Verified: 4 checks passed · 2 user flows",
    );
    expect(
      verifiedSummary(
        run({ checks: [{ name: "compile", outcome: "passed" }] }),
      ),
    ).toBe("Verified: 1 check passed");
    expect(verifiedSummary(run({ status: "FAILED" }))).toBeNull();
    expect(verifiedSummary(run({ purpose: "recheck" }))).toBe(
      "Re-check passed: 4 checks passed · 2 user flows",
    );
  });
});

describe("PlannedFlows", () => {
  it("describes each step in words, as plain text", () => {
    expect(
      describeStep({
        action: "fill",
        target: "Email",
        value: "ada@example.com",
      }),
    ).toBe('Fill "Email" with "ada@example.com"');
    render(
      <PlannedFlows
        flows={[
          {
            name: "Buy <b>now</b>",
            steps: [
              { action: "click", target: "Add to cart" },
              { action: "expect_text", target: "Order confirmed" },
            ],
          },
        ]}
      />,
    );
    expect(screen.getByText("Buy <b>now</b>")).toBeInTheDocument();
    expect(screen.getByText('Click "Add to cart"')).toBeInTheDocument();
    expect(screen.getByText('See "Order confirmed"')).toBeInTheDocument();
  });
});

describe("ProjectVersions", () => {
  const WORKFLOW = {
    id: "wf-1",
    workspace_id: "ws-1",
    prompt: "Build a shop",
    status: "COMPLETED",
    kind: "SOFTWARE_PROJECT",
    base_workflow_id: "wf-0",
    base_head_sha: "0123456789abcdef",
  } as Workflow;

  it("links the previous version and lists newer versions built from this one", async () => {
    const fetchMock = vi.fn<(url: string) => Promise<Response>>(
      async () =>
        new Response(
          JSON.stringify({
            items: [
              {
                ...WORKFLOW,
                id: "wf-2",
                prompt: "Add a checkout",
                status: "RUNNING",
                base_workflow_id: "wf-1",
              },
            ],
            total: 1,
            limit: 50,
            offset: 0,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(
      <QueryClientProvider client={createQueryClient()}>
        <WorkspaceProvider value={{ id: "ws-1", name: "W", role: "MEMBER" }}>
          <ProjectVersions workflow={WORKFLOW} />
        </WorkspaceProvider>
      </QueryClientProvider>,
    );
    const region = await screen.findByRole("region", { name: "Versions" });
    expect(
      within(region).getByRole("link", { name: "the previous version" }),
    ).toHaveAttribute("href", "/w/ws-1/projects/wf-0");
    expect(
      await within(region).findByRole("link", { name: "Add a checkout" }),
    ).toHaveAttribute("href", "/w/ws-1/projects/wf-2");
    const url = new URL(fetchMock.mock.calls[0][0]);
    expect(url.searchParams.get("base_workflow_id")).toBe("wf-1");
  });
});
