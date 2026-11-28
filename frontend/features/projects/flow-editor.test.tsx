import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Workflow } from "@/lib/api/types";
import { createQueryClient } from "@/lib/query-client";
import { WorkspaceProvider } from "@/lib/workspace";

import { cleanFlows, EditablePlannedFlows } from "./flow-editor";

afterEach(() => vi.unstubAllGlobals());

const WORKFLOW = {
  id: "wf-1",
  workspace_id: "ws-1",
  prompt: "Build a recipe site",
  status: "BLOCKED",
  revision: 7,
  kind: "SOFTWARE_PROJECT",
  project_spec: {
    name: "recipe-box",
    stack_profile: "python-3.12-web",
    architecture: "a",
    ui_flows: [
      {
        name: "Add a recipe",
        steps: [
          { action: "click", target: "Add Recipe" },
          { action: "fill", target: "Category", value: "Snack" },
        ],
      },
    ],
  },
} as Workflow;

function renderEditor(workflow: Workflow, canEdit = true) {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <WorkspaceProvider value={{ id: "ws-1", name: "W", role: "MEMBER" }}>
        <EditablePlannedFlows workflow={workflow} canEdit={canEdit} />
      </WorkspaceProvider>
    </QueryClientProvider>,
  );
}

describe("cleanFlows", () => {
  it("drops empty steps and flows and keeps values only on fill steps", () => {
    expect(
      cleanFlows([
        {
          name: " Buy ",
          steps: [
            { action: "click", target: " Checkout ", value: "x" },
            { action: "fill", target: "Email", value: " a@b.c " },
            { action: "expect_text", target: "  " },
          ],
        },
        { name: "", steps: [{ action: "click", target: "Go" }] },
        { name: "Nothing", steps: [] },
      ]),
    ).toEqual([
      {
        name: "Buy",
        steps: [
          { action: "click", target: "Checkout" },
          { action: "fill", target: "Email", value: "a@b.c" },
        ],
      },
    ]);
  });
});

describe("EditablePlannedFlows", () => {
  it("lets a member fix a flow of a blocked project and saves it with the revision", async () => {
    const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async () =>
      new Response(JSON.stringify({ ...WORKFLOW, revision: 8 }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    renderEditor(WORKFLOW);

    await userEvent.click(screen.getByRole("button", { name: "Edit flows" }));
    const value = screen.getByRole("textbox", { name: "Flow 1 step 2 value" });
    await userEvent.clear(value);
    await userEvent.type(value, "Breakfast");
    await userEvent.click(screen.getByRole("button", { name: "Save flows" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const [url, init] = fetchMock.mock.calls[0];
    expect(init?.method).toBe("PATCH");
    expect(new URL(url).pathname).toBe("/api/v1/workspaces/ws-1/workflows/wf-1/ui-flows");
    expect(JSON.parse(String(init?.body))).toEqual({
      revision: 7,
      flows: [
        {
          name: "Add a recipe",
          steps: [
            { action: "click", target: "Add Recipe" },
            { action: "fill", target: "Category", value: "Breakfast" },
          ],
        },
      ],
    });
  });

  it("is read-only while the build runs and for viewers", () => {
    renderEditor({ ...WORKFLOW, status: "RUNNING" });
    expect(screen.queryByRole("button", { name: "Edit flows" })).toBeNull();
    expect(screen.getByText('Fill "Category" with "Snack"')).toBeInTheDocument();
  });
});
