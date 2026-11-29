import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ProjectPreview } from "@/lib/api/types";
import { createQueryClient } from "@/lib/query-client";
import { WorkspaceProvider } from "@/lib/workspace";

import { LivePreview } from "./live-preview";

const LATER = new Date(Date.now() + 10 * 60_000).toISOString();
const PREVIEW: ProjectPreview = {
  id: "p-1",
  status: "RUNNING",
  url: "http://127.0.0.1:49200/",
  error_code: null,
  expires_at: LATER,
  created_at: LATER,
  stopped_at: null,
};

function json(body: unknown) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function renderIt(canStart = true) {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <WorkspaceProvider value={{ id: "ws-1", name: "W", role: "MEMBER" }}>
        <LivePreview workflowId="wf-1" canStart={canStart} />
      </WorkspaceProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("LivePreview (ADR-0078)", () => {
  it("starts a preview when none is running", async () => {
    const fetchMock = vi.fn<
      (url: string, init?: RequestInit) => Promise<Response>
    >(async (_url, init) =>
      init?.method === "POST"
        ? json({ ...PREVIEW, status: "STARTING", url: null })
        : json(null),
    );
    vi.stubGlobal("fetch", fetchMock);
    renderIt();

    await userEvent.click(
      await screen.findByRole("button", { name: "Start live preview" }),
    );
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Starting the app",
    );
    const post = fetchMock.mock.calls.find(([, i]) => i?.method === "POST")!;
    expect(new URL(post[0]).pathname).toBe(
      "/api/v1/workspaces/ws-1/workflows/wf-1/preview",
    );
  });

  it("links to a running preview and stops it", async () => {
    const fetchMock = vi.fn<
      (url: string, init?: RequestInit) => Promise<Response>
    >(async (_url, init) =>
      init?.method === "DELETE"
        ? json({ ...PREVIEW, status: "STOPPED", url: null })
        : json(PREVIEW),
    );
    vi.stubGlobal("fetch", fetchMock);
    renderIt();

    const link = await screen.findByRole("link", { name: "Open the app" });
    expect(link).toHaveAttribute("href", "http://127.0.0.1:49200/");
    expect(screen.getByRole("status")).toHaveTextContent("10 min");
    await userEvent.click(screen.getByRole("button", { name: "Stop" }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, i]) => i?.method === "DELETE")).toBe(
        true,
      ),
    );
    expect(
      await screen.findByRole("button", { name: "Start live preview" }),
    ).toBeInTheDocument();
  });

  it("explains a failed preview and hides actions from viewers", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        json({
          ...PREVIEW,
          status: "FAILED",
          url: null,
          error_code: "APP_DID_NOT_START",
        }),
      ),
    );
    renderIt(false);
    expect(await screen.findByRole("status")).toHaveTextContent(
      "did not start within 45 seconds",
    );
    expect(screen.queryByRole("button")).toBeNull();
  });
});
