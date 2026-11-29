import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ModelKey, ModelKeys, WorkspaceRole } from "@/lib/api/types";
import { createQueryClient } from "@/lib/query-client";
import { WorkspaceProvider } from "@/lib/workspace";

import { ModelKeysCard } from "./model-keys";

const KEY: ModelKey = {
  id: "k-1",
  provider: "anthropic",
  label: "Team key A",
  model: "anthropic/claude-sonnet-5-5",
  key_hint: "…1234",
  position: 0,
  job: null,
  enabled: true,
  resting_until: new Date(Date.now() + 60_000).toISOString(),
  last_error_code: "KEY_QUOTA_EXHAUSTED",
  last_used_at: null,
  test_status: "FAILED",
  test_error_code: "KEY_INVALID",
  tested_at: new Date().toISOString(),
  created_at: new Date().toISOString(),
};
const LIST: ModelKeys = {
  storage_available: true,
  providers: [
    { id: "gemini", name: "Google Gemini" },
    { id: "anthropic", name: "Anthropic" },
    { id: "openai", name: "OpenAI" },
  ],
  jobs: [
    { id: "planning", name: "Planning" },
    { id: "building", name: "Building" },
    { id: "fixing", name: "Fixing" },
    { id: "reviewing", name: "Reviewing" },
  ],
  keys: [KEY],
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderIt(role: WorkspaceRole = "ADMIN") {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <WorkspaceProvider value={{ id: "ws-1", name: "W", role }}>
        <ModelKeysCard />
      </WorkspaceProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("ModelKeysCard (ADR-0082)", () => {
  it("lists keys by hint only, with why they rest and how their test went", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json(LIST)),
    );
    renderIt();
    const list = await screen.findByRole("list", {
      name: "Model keys in order",
    });
    expect(within(list).getByText("Team key A")).toBeInTheDocument();
    expect(within(list).getByText("…1234")).toBeInTheDocument();
    expect(
      within(list).getByText("Resting: Out of credit or quota"),
    ).toBeInTheDocument();
    expect(
      within(list).getByText("Test failed: Key rejected by the provider"),
    ).toBeInTheDocument();
  });

  it("adds a key with its provider, label, model and secret", async () => {
    const fetchMock = vi.fn<
      (url: string, init?: RequestInit) => Promise<Response>
    >(async (_url, init) =>
      init?.method === "POST" ? json(KEY, 201) : json({ ...LIST, keys: [] }),
    );
    vi.stubGlobal("fetch", fetchMock);
    renderIt();
    const form = await screen.findByRole("form", { name: "Add a model key" });
    await userEvent.type(within(form).getByLabelText("Label"), "Gemini main");
    await userEvent.type(
      within(form).getByLabelText("Model"),
      "gemini/gemini-3.5-flash-lite",
    );
    await userEvent.type(
      within(form).getByLabelText("API key"),
      "AIza-secret-9999",
    );
    await userEvent.click(
      within(form).getByRole("button", { name: "Add key" }),
    );

    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, i]) => i?.method === "POST")).toBe(
        true,
      ),
    );
    const [url, init] = fetchMock.mock.calls.find(
      ([, i]) => i?.method === "POST",
    )!;
    expect(new URL(url).pathname).toBe("/api/v1/workspaces/ws-1/model-keys");
    expect(JSON.parse(String(init?.body))).toEqual({
      provider: "gemini",
      label: "Gemini main",
      model: "gemini/gemini-3.5-flash-lite",
      key: "AIza-secret-9999",
      job: null,
    });
    // The secret field is cleared once the key is stored.
    await waitFor(() =>
      expect(within(form).getByLabelText("API key")).toHaveValue(""),
    );
  });

  it("explains missing key storage and keeps the page to admins", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json({ ...LIST, storage_available: false, keys: [] })),
    );
    const { unmount } = renderIt();
    expect(
      await screen.findByText("Key storage is not set up"),
    ).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Add a model key" })).toBeNull();
    unmount();

    const fetchMock = vi.fn(async () => json(LIST));
    vi.stubGlobal("fetch", fetchMock);
    renderIt("MEMBER");
    expect(
      screen.getByText("Only workspace admins can manage model keys."),
    ).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
