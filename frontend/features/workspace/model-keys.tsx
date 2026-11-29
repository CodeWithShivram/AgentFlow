"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  KeyRoundIcon,
  PlusIcon,
  Trash2Icon,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/common/confirm-dialog";
import { FormField } from "@/components/common/form-field";
import { RelativeTime } from "@/components/common/relative-time";
import { ErrorState, ListSkeleton } from "@/components/common/states";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { api } from "@/lib/api";
import type { ModelKey, ModelKeys } from "@/lib/api/types";
import { useActionErrors } from "@/lib/hooks/use-action-errors";
import { useCan, useWorkspace } from "@/lib/workspace";

/** Why a key rests or failed its test (fixed codes from the API), for people. */
export const KEY_PROBLEMS: Record<string, string> = {
  KEY_RATE_LIMITED: "Rate limited",
  KEY_QUOTA_EXHAUSTED: "Out of credit or quota",
  KEY_INVALID: "Key rejected by the provider",
  MODEL_NOT_FOUND: "Model not available to this key",
  MODEL_UNAVAILABLE: "Provider unavailable",
  MODEL_CALL_FAILED: "Call failed",
};

const MODEL_EXAMPLES: Record<string, string> = {
  gemini: "gemini/gemini-3.5-flash-lite",
  anthropic: "anthropic/claude-sonnet-5-5",
  openai: "openai/<model>",
};

/** "Used for": every job, or one job (ADR-0083). */
const ALL_JOBS = "all";

const keysKey = (workspaceId: string) =>
  ["workspaces", workspaceId, "model-keys"] as const;

function problem(code: string | null): string {
  return code ? (KEY_PROBLEMS[code] ?? code) : "";
}

/**
 * Settings → Model providers (ADR-0082): the workspace's own model keys, tried in order. A key
 * that is rate limited or out of credit rests for a while and the next one is used. Keys are
 * encrypted on the server and never shown again, only their last four characters.
 */
export function ModelKeysCard() {
  const workspace = useWorkspace();
  const isAdmin = useCan("ADMIN");
  const queryClient = useQueryClient();
  const errors = useActionErrors();
  const query = useQuery({
    queryKey: keysKey(workspace.id),
    queryFn: () => api.modelKeys.list(workspace.id),
    enabled: isAdmin,
    // While a test runs, look again soon.
    refetchInterval: (q) =>
      q.state.data?.keys.some((k) => k.test_status === "PENDING")
        ? 3_000
        : false,
  });
  const refresh = () =>
    void queryClient.invalidateQueries({ queryKey: keysKey(workspace.id) });
  const act = useMutation({
    mutationFn: (run: () => Promise<unknown>) => run(),
    onSuccess: refresh,
    onError: (error) => errors.handle(error),
  });

  return (
    <Card role="region" aria-label="Model providers">
      <CardHeader>
        <CardTitle>
          <h2>Model providers</h2>
        </CardTitle>
        <CardDescription>
          Your workspace&apos;s own model keys, tried in this order. A key that
          is rate limited or out of credit rests for a while and the next one is
          used. Keys are encrypted and never shown again. Without keys,
          AgentFlow&apos;s own model is used.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!isAdmin ? (
          <p className="text-sm text-muted-foreground">
            Only workspace admins can manage model keys.
          </p>
        ) : query.isPending ? (
          <ListSkeleton rows={2} label="Loading model keys" />
        ) : query.isError ? (
          <ErrorState
            error={query.error}
            onRetry={() => void query.refetch()}
          />
        ) : (
          <KeyManager
            data={query.data}
            busy={act.isPending}
            run={(fn) => act.mutate(fn)}
            onAdded={refresh}
          />
        )}
      </CardContent>
    </Card>
  );
}

function KeyManager({
  data,
  busy,
  run,
  onAdded,
}: {
  data: ModelKeys;
  busy: boolean;
  run: (fn: () => Promise<unknown>) => void;
  onAdded: () => void;
}) {
  const workspace = useWorkspace();
  const [deleting, setDeleting] = useState<ModelKey | null>(null);
  const [replacing, setReplacing] = useState<string | null>(null);
  const providerName = (id: string) =>
    data.providers.find((p) => p.id === id)?.name ?? id;
  const move = (index: number, by: number) => {
    const ids = data.keys.map((k) => k.id);
    const [moved] = ids.splice(index, 1);
    ids.splice(index + by, 0, moved!);
    run(() => api.modelKeys.reorder(workspace.id, ids));
  };

  return (
    <>
      {!data.storage_available ? (
        <Alert>
          <AlertTitle>Key storage is not set up</AlertTitle>
          <AlertDescription>
            The server needs MODEL_KEYS_MASTER_KEY in its .env to store keys
            (python -m app.llm.keys new-master-key prints one).
          </AlertDescription>
        </Alert>
      ) : null}
      {data.keys.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No keys yet: calls use AgentFlow&apos;s own model.
        </p>
      ) : (
        <ol className="space-y-2" aria-label="Model keys in order">
          {data.keys.map((key, index) => (
            <li
              key={key.id}
              className="flex flex-wrap items-center gap-3 rounded-md border p-3"
            >
              <span className="w-6 text-sm text-muted-foreground">
                {index + 1}.
              </span>
              <div className="min-w-48 flex-1">
                <p className="font-medium">{key.label}</p>
                <p className="text-xs text-muted-foreground">
                  {providerName(key.provider)} · {key.model} ·{" "}
                  <span className="font-mono">{key.key_hint}</span>
                </p>
                <p className="mt-1 flex flex-wrap gap-2 text-xs" role="status">
                  {key.resting_until ? (
                    <Badge variant="outline">
                      Resting: {problem(key.last_error_code)}
                    </Badge>
                  ) : null}
                  {key.test_status === "PENDING" ? (
                    <Badge variant="outline">Testing…</Badge>
                  ) : key.test_status === "OK" ? (
                    <Badge variant="outline">Test passed</Badge>
                  ) : key.test_status === "FAILED" ? (
                    <Badge variant="destructive">
                      Test failed: {problem(key.test_error_code)}
                    </Badge>
                  ) : null}
                  {key.last_used_at ? (
                    <span className="text-muted-foreground">
                      Last used <RelativeTime value={key.last_used_at} />
                    </span>
                  ) : null}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1">
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`Move ${key.label} up`}
                  disabled={busy || index === 0}
                  onClick={() => move(index, -1)}
                >
                  <ArrowUpIcon />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`Move ${key.label} down`}
                  disabled={busy || index === data.keys.length - 1}
                  onClick={() => move(index, 1)}
                >
                  <ArrowDownIcon />
                </Button>
                <Select
                  value={key.job ?? ALL_JOBS}
                  disabled={busy}
                  onValueChange={(job) =>
                    run(() =>
                      api.modelKeys.update(workspace.id, key.id, {
                        job: job === ALL_JOBS ? "" : job,
                      }),
                    )
                  }
                >
                  <SelectTrigger
                    size="sm"
                    aria-label={`${key.label} used for`}
                    className="w-36"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={ALL_JOBS}>All jobs</SelectItem>
                    {data.jobs.map((job) => (
                      <SelectItem key={job.id} value={job.id}>
                        {job.name} only
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Switch
                  aria-label={`${key.label} enabled`}
                  checked={key.enabled}
                  disabled={busy}
                  onCheckedChange={(enabled) =>
                    run(() =>
                      api.modelKeys.update(workspace.id, key.id, { enabled }),
                    )
                  }
                />
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busy || key.test_status === "PENDING"}
                  onClick={() =>
                    run(() => api.modelKeys.test(workspace.id, key.id))
                  }
                >
                  Test
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busy || !data.storage_available}
                  onClick={() =>
                    setReplacing(replacing === key.id ? null : key.id)
                  }
                >
                  <KeyRoundIcon data-icon="inline-start" />
                  Replace key
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`Delete ${key.label}`}
                  disabled={busy}
                  onClick={() => setDeleting(key)}
                >
                  <Trash2Icon />
                </Button>
              </div>
              {replacing === key.id ? (
                <ReplaceKey
                  label={key.label}
                  onSave={(secret) => {
                    setReplacing(null);
                    run(() =>
                      api.modelKeys.update(workspace.id, key.id, {
                        key: secret,
                      }),
                    );
                  }}
                />
              ) : null}
            </li>
          ))}
        </ol>
      )}
      {data.storage_available ? (
        <AddKey providers={data.providers} jobs={data.jobs} onAdded={onAdded} />
      ) : null}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => (open ? null : setDeleting(null))}
        title={`Delete ${deleting?.label ?? "this key"}?`}
        description="The key is erased from AgentFlow. Usage history still names it."
        confirmLabel="Delete key"
        onConfirm={() => {
          const target = deleting;
          setDeleting(null);
          if (target) run(() => api.modelKeys.remove(workspace.id, target.id));
        }}
      />
    </>
  );
}

function ReplaceKey({
  label,
  onSave,
}: {
  label: string;
  onSave: (key: string) => void;
}) {
  const [secret, setSecret] = useState("");
  const id = `replace-${label.replace(/\W+/g, "-")}`;
  return (
    <form
      className="flex w-full flex-wrap items-end gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        if (secret.trim().length >= 8) onSave(secret.trim());
      }}
    >
      <FormField id={id} label={`New key for ${label}`} className="flex-1">
        <Input
          id={id}
          type="password"
          autoComplete="off"
          value={secret}
          onChange={(e) => setSecret(e.target.value)}
        />
      </FormField>
      <Button type="submit" size="sm" disabled={secret.trim().length < 8}>
        Save key
      </Button>
    </form>
  );
}

function AddKey({
  providers,
  jobs,
  onAdded,
}: {
  providers: { id: string; name: string }[];
  jobs: { id: string; name: string }[];
  onAdded: () => void;
}) {
  const [job, setJob] = useState(ALL_JOBS);
  const workspace = useWorkspace();
  const errors = useActionErrors();
  const [provider, setProvider] = useState(providers[0]?.id ?? "gemini");
  const [label, setLabel] = useState("");
  const [model, setModel] = useState("");
  const [secret, setSecret] = useState("");
  const add = useMutation({
    mutationFn: () =>
      api.modelKeys.create(workspace.id, {
        provider,
        label: label.trim(),
        model: model.trim(),
        key: secret.trim(),
        job: job === ALL_JOBS ? null : job,
      }),
    onSuccess: () => {
      setLabel("");
      setModel("");
      setSecret("");
      toast.success("Key added. Use Test to check it.");
      onAdded();
    },
    onError: (error) => errors.handle(error),
  });
  const ready =
    label.trim() !== "" &&
    model.trim().startsWith(`${provider}/`) &&
    secret.trim().length >= 8;

  return (
    <form
      className="grid gap-3 rounded-md border p-3 sm:grid-cols-2"
      aria-label="Add a model key"
      onSubmit={(event) => {
        event.preventDefault();
        if (ready) add.mutate();
      }}
    >
      <FormField id="key-provider" label="Provider">
        <Select value={provider} onValueChange={setProvider}>
          <SelectTrigger id="key-provider">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {providers.map((p) => (
              <SelectItem key={p.id} value={p.id}>
                {p.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </FormField>
      <FormField id="key-label" label="Label">
        <Input
          id="key-label"
          value={label}
          maxLength={100}
          placeholder="e.g. Team key A"
          onChange={(e) => setLabel(e.target.value)}
        />
      </FormField>
      <FormField
        id="key-model"
        label="Model"
        hint={`A ${provider}/… model name, e.g. ${MODEL_EXAMPLES[provider] ?? `${provider}/<model>`}`}
      >
        <Input
          id="key-model"
          value={model}
          maxLength={200}
          onChange={(e) => setModel(e.target.value)}
        />
      </FormField>
      <FormField
        id="key-job"
        label="Used for"
        hint="Keys for one job are tried first for it, then keys for all jobs. A job no key covers uses AgentFlow's own model."
      >
        <Select value={job} onValueChange={setJob}>
          <SelectTrigger id="key-job">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL_JOBS}>All jobs</SelectItem>
            {jobs.map((option) => (
              <SelectItem key={option.id} value={option.id}>
                {option.name} only
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </FormField>
      <FormField id="key-secret" label="API key">
        <Input
          id="key-secret"
          type="password"
          autoComplete="off"
          value={secret}
          onChange={(e) => setSecret(e.target.value)}
        />
      </FormField>
      <div className="sm:col-span-2">
        <Button type="submit" size="sm" disabled={!ready || add.isPending}>
          <PlusIcon data-icon="inline-start" />
          Add key
        </Button>
      </div>
    </form>
  );
}
