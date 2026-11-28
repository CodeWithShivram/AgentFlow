import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Workflow } from "@/lib/api/types";
import { createQueryClient } from "@/lib/query-client";
import { WorkspaceProvider } from "@/lib/workspace";

import { BuildForMe } from "./build-for-me";

const BASE = {
  id: "wf-1",
  workspace_id: "ws-1",
  prompt: "Build a recipe site",
  status: "PENDING",
  revision: 1,
  kind: "SOFTWARE_PROJECT",
  autopilot_user_id: null,
  autopilot_stop_reason: null,
} as Workflow;

function json(body: unknown) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function renderIt(workflow: Workflow) {
  // Strict Mode, as in `next dev`.
  return render(
    <StrictMode>
      <QueryClientProvider client={createQueryClient()}>
        <WorkspaceProvider value={{ id: "ws-1", name: "W", role: "MEMBER" }}>
          <BuildForMe workflow={workflow} />
        </WorkspaceProvider>
      </QueryClientProvider>
    </StrictMode>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("BuildForMe (server-side, ADR-0077)", () => {
  it("starts the autopilot on the server after confirmation", async () => {
    const fetchMock = vi.fn<
      (url: string, init?: RequestInit) => Promise<Response>
    >(async () => json({ ...BASE, autopilot_user_id: "u-1" }));
    vi.stubGlobal("fetch", fetchMock);
    renderIt(BASE);

    await userEvent.click(
      screen.getByRole("button", { name: "Build it for me" }),
    );
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("you can close this page");
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Build it" }),
    );

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(init?.method).toBe("POST");
    expect(new URL(url).pathname).toBe(
      "/api/v1/workspaces/ws-1/workflows/wf-1/autopilot",
    );
  });

  it("shows that it is running, and stops it on request", async () => {
    const fetchMock = vi.fn<
      (url: string, init?: RequestInit) => Promise<Response>
    >(async () => json({ ...BASE, autopilot_stop_reason: "USER" }));
    vi.stubGlobal("fetch", fetchMock);
    renderIt({
      ...BASE,
      status: "AWAITING_APPROVAL",
      autopilot_user_id: "u-1",
    });

    expect(screen.getByRole("status")).toHaveTextContent(
      "Building automatically. You can close this page. Waiting for an admin to approve the plan.",
    );
    await userEvent.click(screen.getByRole("button", { name: "Stop" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(fetchMock.mock.calls[0]![1]?.method).toBe("DELETE");
  });

  it("explains why it stopped", () => {
    renderIt({
      ...BASE,
      status: "PLANNING",
      autopilot_stop_reason: "QUESTIONS",
    });
    expect(screen.getByRole("status")).toHaveTextContent(
      "the planner has questions for you",
    );
  });
});
