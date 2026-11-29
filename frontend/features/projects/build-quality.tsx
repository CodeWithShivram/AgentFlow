"use client";

import { useQuery } from "@tanstack/react-query";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import type { BuildRate, StackQuality } from "@/lib/api/types";
import { useWorkspace } from "@/lib/workspace";

const DAYS = 30;

/** "3 of 4 (75%)", or "Not measured" when nothing was (never 0%). */
export function formatRate(rate: BuildRate): string {
  if (rate.value === null) return "Not measured";
  return `${rate.numerator} of ${rate.denominator} (${Math.round(rate.value * 100)}%)`;
}

function fixRounds(stack: StackQuality): string {
  return stack.average_fix_rounds === null
    ? "Not measured"
    : stack.average_fix_rounds.toFixed(1);
}

/**
 * Build quality (ADR-0083): how often projects passed their checks the first time and the fix
 * rounds the rest needed, per stack, over the last 30 days. Shows whether changes to models,
 * rules or checks help.
 */
export function BuildQuality() {
  const workspace = useWorkspace();
  const query = useQuery({
    queryKey: ["workspaces", workspace.id, "analytics", "builds", DAYS],
    queryFn: () => api.analytics.builds(workspace.id, DAYS),
  });
  // Nothing (rather than a broken page) until a well-formed report arrives.
  if (!query.data?.overall) return null;
  const { overall, stacks } = query.data;
  return (
    <Card role="region" aria-label="Build quality">
      <CardHeader>
        <CardTitle>
          <h2>Build quality, last {DAYS} days</h2>
        </CardTitle>
        <CardDescription>
          {overall.projects === 0
            ? "No project has reached its checks in this period yet."
            : `Passed the checks first time: ${formatRate(overall.passed_first_time)}. Passed in the end: ${formatRate(overall.passed_eventually)}. Average fix rounds: ${fixRounds(overall)}.`}
        </CardDescription>
      </CardHeader>
      {stacks.length > 1 ? (
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Stack</TableHead>
                <TableHead>Projects</TableHead>
                <TableHead>First time</TableHead>
                <TableHead>In the end</TableHead>
                <TableHead>Avg. fix rounds</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {stacks.map((stack) => (
                <TableRow key={stack.stack_profile}>
                  <TableCell className="font-mono text-xs">
                    {stack.stack_profile}
                  </TableCell>
                  <TableCell>{stack.projects}</TableCell>
                  <TableCell>{formatRate(stack.passed_first_time)}</TableCell>
                  <TableCell>{formatRate(stack.passed_eventually)}</TableCell>
                  <TableCell>{fixRounds(stack)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      ) : null}
    </Card>
  );
}
