import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { BuildQualityReport, StackQuality } from "@/lib/api/types";
import { createQueryClient } from "@/lib/query-client";
import { WorkspaceProvider } from "@/lib/workspace";

import { BuildQuality, formatRate } from "./build-quality";

function stack(
  name: string,
  first: [number, number],
  rounds: number | null,
): StackQuality {
  return {
    stack_profile: name,
    projects: first[1],
    passed_first_time: {
      numerator: first[0],
      denominator: first[1],
      value: first[1] ? first[0] / first[1] : null,
    },
    passed_eventually: { numerator: first[1], denominator: first[1], value: 1 },
    average_fix_rounds: rounds,
  };
}

function renderWith(report: BuildQualityReport) {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () =>
        new Response(JSON.stringify(report), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
    ),
  );
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <WorkspaceProvider value={{ id: "ws-1", name: "W", role: "VIEWER" }}>
        <BuildQuality />
      </WorkspaceProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("BuildQuality (ADR-0083)", () => {
  it("never shows 0% for something not measured", () => {
    expect(formatRate({ numerator: 0, denominator: 0, value: null })).toBe(
      "Not measured",
    );
    expect(formatRate({ numerator: 3, denominator: 4, value: 0.75 })).toBe(
      "3 of 4 (75%)",
    );
  });

  it("summarises all projects and lists each stack", async () => {
    renderWith({
      days: 30,
      overall: stack("all", [3, 5], 0.8),
      stacks: [
        stack("node-24-react", [1, 2], 1.5),
        stack("python-3.12-web", [2, 3], 0.3),
      ],
    });
    expect(
      await screen.findByText(/Passed the checks first time: 3 of 5 \(60%\)/),
    ).toBeInTheDocument();
    expect(screen.getByText(/Average fix rounds: 0\.8/)).toBeInTheDocument();
    expect(
      screen.getByRole("cell", { name: "node-24-react" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("cell", { name: "1 of 2 (50%)" }),
    ).toBeInTheDocument();
  });

  it("says when nothing has been measured yet", async () => {
    renderWith({ days: 30, overall: stack("all", [0, 0], null), stacks: [] });
    expect(
      await screen.findByText(
        "No project has reached its checks in this period yet.",
      ),
    ).toBeInTheDocument();
  });
});
