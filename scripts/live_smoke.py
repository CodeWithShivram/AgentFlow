"""Live smoke test (Step 9.26, ADR-0071): one real project through the running stack.

Registers a throwaway user, creates a software project from a fixed prompt, plans, confirms,
approves and starts it through the public API (the same steps as "Build it for me"), follows it to
the end, and prints what matters for comparing runs: outcome, time, first-gate result, fix rounds,
planned flows, and model calls and tokens. Uses the configured model provider: with a real model
this costs money. Prints no secrets.

Run with scripts/live-smoke.ps1, or from backend/: uv run python ../scripts/live_smoke.py
"""

import argparse
import sys
import time
import uuid
from typing import Any

import httpx

DEFAULT_PROMPT = (
    "Build a small to-do list website named todo-lite. A Python FastAPI backend stores tasks in "
    "SQLite (id, title, done) using the standard sqlite3 module, with GET /api/tasks, "
    "POST /api/tasks and PATCH /api/tasks/{id}. The frontend is one page in plain HTML, CSS and "
    "JavaScript: a list of tasks with a checkbox to mark them done and an add-task form. Include "
    "pytest tests for the API and a README."
)
FINAL_PHASES = {"COMPLETED", "FAILED", "CANCELLED", "NEEDS_ATTENTION"}


def log(*parts: object) -> None:
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


class Api:
    def __init__(self, base: str) -> None:
        self.client = httpx.Client(
            base_url=base, headers={"Origin": "http://localhost:3000"}, timeout=60
        )

    def _csrf(self) -> dict[str, str]:
        return {"X-CSRF-Token": self.client.cookies.get("agentflow_csrf") or ""}

    def call(self, method: str, path: str, **kwargs: Any) -> Any:
        for attempt in range(2):
            response = self.client.request(method, path, headers=self._csrf(), **kwargs)
            if response.status_code == 401 and attempt == 0 and not path.startswith("/auth/"):
                self.client.post("/auth/refresh", headers=self._csrf())
                continue
            break
        if response.status_code >= 400:
            raise SystemExit(
                f"{method} {path} failed: HTTP {response.status_code} {response.text[:300]}"
            )
        return response.json() if response.content else None


def wait(api: Api, path: str, done: Any, timeout: float, every: float = 3) -> Any:
    deadline = time.time() + timeout
    while time.time() < deadline:
        current = api.call("GET", path)
        if done(current):
            return current
        time.sleep(every)
    raise SystemExit(f"timed out waiting on {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8010/api/v1")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--timeout", type=float, default=1800, help="seconds for the build")
    args = parser.parse_args()

    api = Api(args.api)
    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    api.call(
        "POST", "/auth/register", json={"email": email, "password": "correct-horse-battery-staple"}
    )
    workspace = api.call("GET", "/auth/me")["memberships"][0]["workspace_id"]
    base = f"/workspaces/{workspace}/workflows"
    started = time.time()
    project = api.call("POST", base, json={"prompt": args.prompt, "kind": "SOFTWARE_PROJECT"})
    url = f"{base}/{project['id']}"
    log("project", project["id"], "user", email)

    api.call(
        "POST",
        f"{url}/transitions",
        json={"to_status": "PLANNING", "revision": project["revision"]},
    )
    planned = wait(
        api,
        url,
        lambda w: w["plan_status"] in ("READY", "FAILED") or w["analysis_status"] == "FAILED",
        600,
    )
    if planned["plan_status"] != "READY":
        log("planning failed:", planned["analysis_status"], planned["plan_status"])
        return 1
    versions = api.call("GET", f"{url}/plan-drafts")["items"]
    latest = max(v["version"] for v in versions)
    draft = api.call("GET", f"{url}/plan-drafts/{latest}")
    if any(issue["severity"] == "error" for issue in draft["issues"]):
        log("plan has errors:", [issue["code"] for issue in draft["issues"]])
        return 1
    flows = (draft["plan"].get("project") or {}).get("ui_flows") or []
    log(
        "plan:",
        len(draft["plan"]["tasks"]),
        "tasks,",
        len(flows),
        "flows, profile",
        (draft["plan"].get("project") or {}).get("stack_profile"),
    )
    confirmed = api.call(
        "POST", f"{url}/plan-drafts/{latest}/confirm",
        json={"revision": planned["revision"], "acknowledge_warnings": True},
    )  # fmt: skip
    for target in ("AWAITING_APPROVAL", "READY"):
        confirmed = api.call(
            "POST",
            f"{url}/transitions",
            json={"to_status": target, "revision": confirmed["revision"]},
        )
    api.call("POST", f"{url}/start", json={"revision": confirmed["revision"]})
    log("building...")

    progress = wait(
        api, f"{url}/progress",
        lambda p: (
            p["phase"] in FINAL_PHASES and "running" not in (p["integration"], p["package"])
        ),
        args.timeout, every=10,
    )  # fmt: skip
    runs = list(reversed(api.call("GET", f"{url}/integrations")))  # oldest first
    gates = [r for r in runs if r.get("purpose", "gate") == "gate"]
    packages = api.call("GET", f"{url}/packages")
    usage = api.call(
        "GET",
        f"/workspaces/{workspace}/analytics/tokens",
        params={"tz": "UTC", "group_by": "workflow"},
    )
    row: dict[str, Any] = next(
        (r for r in usage.get("rows", []) if r.get("key") == project["id"]), {}
    )
    flows_ran = max((c.get("ui_flows") or 0 for r in gates for c in r["checks"]), default=0)

    summary = {
        "outcome": progress["phase"],
        "minutes": round((time.time() - started) / 60, 1),
        "first_gate": gates[0]["status"] if gates else "none",
        "gate_runs": len(gates),
        "fix_rounds": max(len(gates) - 1, 0),
        "planned_flows": len(flows),
        "flows_in_last_gate": flows_ran,
        "package": packages[0]["label"]
        if packages and packages[0]["status"] == "READY"
        else "none",
        "model_calls": row.get("calls"),
        "input_tokens": row.get("input_tokens"),
        "output_tokens": row.get("output_tokens"),
    }
    print()
    for key, value in summary.items():
        print(f"  {key:<18} {value}")
    if gates and gates[-1]["status"] != "PASSED":
        for check in gates[-1]["checks"]:
            if check["outcome"] == "failed":
                print(
                    f"\n  failed check {check['name']}:\n"
                    + (check.get("output") or "").strip()[-1200:]
                )
    return 0 if progress["phase"] == "COMPLETED" and summary["package"] == "VERIFIED" else 1


if __name__ == "__main__":
    sys.exit(main())
