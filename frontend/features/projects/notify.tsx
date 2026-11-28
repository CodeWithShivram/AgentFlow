"use client";

import { BellIcon } from "lucide-react";
import { useEffect, useReducer, useRef, useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import type { ProjectPhase } from "@/lib/api/types";

/** Phases worth a notification: the build finished, failed or needs a person. */
export const NOTIFY_PHASES: ReadonlySet<ProjectPhase> = new Set([
  "COMPLETED",
  "FAILED",
  "NEEDS_ATTENTION",
]);

const MESSAGES: Partial<Record<ProjectPhase, string>> = {
  COMPLETED: "The build is complete and verified. Your download is ready.",
  FAILED: "The build failed. Open the project to see why.",
  NEEDS_ATTENTION: "The build needs you. Open the project to continue.",
};

function supported(): boolean {
  return typeof window !== "undefined" && "Notification" in window;
}

/**
 * Notifies once when a watched project's phase changes into a NOTIFY_PHASES phase while the
 * page is in the background, if the person allowed notifications (Step 9.29).
 */
export function useBuildNotification(
  name: string,
  phase: ProjectPhase | undefined,
) {
  const previous = useRef<ProjectPhase | undefined>(phase);
  useEffect(() => {
    const before = previous.current;
    previous.current = phase;
    if (!phase || !before || before === phase || !NOTIFY_PHASES.has(phase))
      return;
    if (!supported() || Notification.permission !== "granted") return;
    if (document.visibilityState === "visible") return;
    try {
      new Notification(`AgentFlow: ${name}`, {
        body: MESSAGES[phase],
        tag: `agentflow-${name}`,
      });
    } catch {
      // Some browsers only allow notifications from a service worker; the page still updates.
    }
  }, [name, phase]);
}

/** Asks for permission to notify; shown only while the browser has not been asked yet. */
export function NotifyButton() {
  // Read from the browser on the client (the server renders nothing); re-read after asking.
  const [, refresh] = useReducer((n: number) => n + 1, 0);
  const permission = useSyncExternalStore(
    () => () => {},
    () => (supported() ? Notification.permission : "unsupported"),
    () => "unsupported",
  );
  if (permission === "granted") {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
        <BellIcon className="size-3.5" aria-hidden /> Notifications on
      </span>
    );
  }
  if (permission !== "default") return null;
  return (
    <Button
      variant="outline"
      size="sm"
      onClick={() => {
        void Notification.requestPermission().then(() => refresh());
      }}
    >
      <BellIcon data-icon="inline-start" />
      Notify me when it&apos;s done
    </Button>
  );
}
