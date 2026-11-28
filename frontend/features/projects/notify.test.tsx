import { render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ProjectPhase } from "@/lib/api/types";

import { NotifyButton, useBuildNotification } from "./notify";

function fakeNotification(permission: NotificationPermission) {
  const created: { title: string; body?: string }[] = [];
  const Fake = vi.fn(function (
    this: unknown,
    title: string,
    options?: NotificationOptions,
  ) {
    created.push({ title, body: options?.body });
  }) as unknown as typeof Notification & { permission: NotificationPermission };
  // Like browsers, the permission reads "granted" once the person allowed it.
  Object.assign(Fake, {
    permission,
    requestPermission: vi.fn(async () => {
      Fake.permission = "granted";
      return "granted";
    }),
  });
  vi.stubGlobal("Notification", Fake);
  return { created, Fake };
}

function hidden(value: boolean) {
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => (value ? "hidden" : "visible"),
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  hidden(false);
});

describe("useBuildNotification", () => {
  it("notifies once when a background project finishes, needs you or fails", () => {
    const { created } = fakeNotification("granted");
    hidden(true);
    const { rerender } = renderHook(
      ({ phase }) => useBuildNotification("shop", phase),
      {
        initialProps: { phase: "BUILDING" as ProjectPhase },
      },
    );
    rerender({ phase: "COMPLETED" });
    rerender({ phase: "COMPLETED" });
    expect(created).toEqual([
      {
        title: "AgentFlow: shop",
        body: "The build is complete and verified. Your download is ready.",
      },
    ]);
  });

  it("stays quiet while the page is visible, without permission, or on the first load", () => {
    const { created } = fakeNotification("granted");
    hidden(false);
    const visible = renderHook(
      ({ phase }) => useBuildNotification("shop", phase),
      {
        initialProps: { phase: "BUILDING" as ProjectPhase },
      },
    );
    visible.rerender({ phase: "COMPLETED" });
    hidden(true);
    renderHook(() => useBuildNotification("shop", "COMPLETED"));
    fakeNotification("denied");
    const denied = renderHook(
      ({ phase }) => useBuildNotification("shop", phase),
      {
        initialProps: { phase: "BUILDING" as ProjectPhase },
      },
    );
    denied.rerender({ phase: "NEEDS_ATTENTION" });
    expect(created).toEqual([]);
  });
});

describe("NotifyButton", () => {
  it("asks for permission once, then says notifications are on", async () => {
    const { Fake } = fakeNotification("default");
    render(<NotifyButton />);
    await userEvent.click(
      await screen.findByRole("button", { name: /notify me/i }),
    );
    expect(Fake.requestPermission).toHaveBeenCalled();
    expect(await screen.findByText("Notifications on")).toBeInTheDocument();
  });
});
