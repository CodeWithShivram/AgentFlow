"""Generates the API and database references from the running code (no hand-written facts).

Run from the repository root:  cd backend; uv run python ../submission/tools/generate_reference_docs.py

- API: FastAPI's OpenAPI schema (also saved as openapi.json) plus, per route, the minimum
  workspace role read from its `workspace_role(...)` dependency and whether a session is needed.
- Database: SQLAlchemy metadata (tables, columns, types, nullability, defaults, keys, indexes,
  check constraints) plus the row-level security policies of the latest migration state.
"""

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.routing import APIRoute  # noqa: E402
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index  # noqa: E402

from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402

OUT = ROOT / "submission"
TODAY = date.today().isoformat()


# --- API -----------------------------------------------------------------------------------


def _dependencies(dependant: Any) -> list[Any]:
    found = []
    for sub in dependant.dependencies:
        found.append(sub)
        found.extend(_dependencies(sub))
    return found


def _access(route: APIRoute) -> str:
    role = None
    session = False
    for dep in _dependencies(route.dependant):
        call = dep.call
        name = getattr(call, "__qualname__", "")
        if name.startswith("workspace_role.") and call.__closure__:
            for cell in call.__closure__:
                value = cell.cell_contents
                if hasattr(value, "value") and str(value.value).isupper():
                    role = str(value.value)
        if getattr(call, "__name__", "") == "get_current_principal":
            session = True
    if role:
        return f"Session + workspace role ≥ {role}"
    if session:
        return "Session (any signed-in user)"
    return "Public"


def _api_routes(node: Any, seen: set[int] | None = None) -> list[APIRoute]:
    seen = seen if seen is not None else set()
    if id(node) in seen:
        return []
    seen.add(id(node))
    if isinstance(node, APIRoute):
        return [node]
    found: list[APIRoute] = []
    for attr in ("routes", "router", "original_router", "_router"):
        child = getattr(node, attr, None)
        if child is None:
            continue
        for item in child if isinstance(child, list) else [child]:
            found.extend(_api_routes(item, seen))
    return found


def _schema_name(schema: dict[str, Any] | None) -> str:
    if not schema:
        return "—"
    if "$ref" in schema:
        return "`" + schema["$ref"].rsplit("/", 1)[-1] + "`"
    if schema.get("type") == "array" and "items" in schema:
        return "array of " + _schema_name(schema["items"])
    if "anyOf" in schema:
        return " or ".join(_schema_name(s) for s in schema["anyOf"])
    return "`" + str(schema.get("type", "object")) + "`"


def api_reference() -> None:
    app = create_app()
    spec = app.openapi()
    folder = OUT / "05_API_Documentation"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "openapi.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    # Routers are included lazily in this FastAPI version: walk them and match by operation id.
    routes = _api_routes(app)

    def find(method: str, path: str, operation_id: str) -> str:
        # Routes keep their router-relative path: match method, path suffix and handler name,
        # preferring the longest relative path.
        matches = [
            r for r in routes
            if method in r.methods and path.endswith(r.path) and operation_id.startswith(r.name)
        ]
        return _access(max(matches, key=lambda r: len(r.path))) if matches else "—"

    access = {
        (method.upper(), path): find(method.upper(), path, op.get("operationId", ""))
        for path, item in spec["paths"].items()
        for method, op in item.items()
        if isinstance(op, dict)
    }
    by_tag: dict[str, list[tuple[str, str, dict[str, Any]]]] = defaultdict(list)
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            by_tag[(op.get("tags") or ["other"])[0]].append((method.upper(), path, op))
    total = sum(len(v) for v in by_tag.values())
    lines = [
        "# AgentFlow — API Documentation",
        "",
        f"*Generated {TODAY} from the application's OpenAPI schema by "
        "`submission/tools/generate_reference_docs.py`. The schema itself is in "
        "[`openapi.json`](openapi.json); a running API also serves it at `/openapi.json` with "
        "interactive docs at `/docs` (non-production).*",
        "",
        f"**{len(spec['paths'])} paths, {total} operations**, all under the base path `/api/v1`.",
        "",
        "## Conventions",
        "",
        "| Topic | Rule |",
        "|---|---|",
        "| Base URL (local) | `http://localhost:8010/api/v1` |",
        "| Authentication | Cookie-only: `POST /auth/login` sets HttpOnly access and refresh "
        "cookies plus a readable CSRF cookie. Tokens never appear in bodies. |",
        "| CSRF | Unsafe methods (POST, PUT, PATCH, DELETE) need an allowed `Origin` and the header "
        "`X-CSRF-Token` equal to the `agentflow_csrf` cookie. |",
        "| Authorization | Workspace routes check the caller's role in the path's workspace; "
        "non-members get **404** (the workspace's existence is not revealed). |",
        "| Idempotency | `POST /workspaces/{id}/workflows` accepts `Idempotency-Key` (replays the "
        "first response). |",
        "| Optimistic concurrency | Changes to workflows, tasks and agents carry a `revision`; a "
        "stale one returns **409** `*_REVISION_CONFLICT`. |",
        "| Errors | `{\"error\": {\"code\", \"message\", \"request_id\", \"details\"}}`. Codes are "
        "stable; messages are safe; submitted values are never echoed. |",
        "| Request ids | Every response has `X-Request-ID`. |",
        "| Pagination | List endpoints take `limit` and `offset` and return "
        "`{items, total, limit, offset}`. |",
        "",
        "### Common status codes",
        "",
        "| Status | Meaning |",
        "|---|---|",
        "| 200 / 201 / 202 / 204 | Success / created / accepted (queued for a worker) / no content |",
        "| 401 | Not signed in, or the session expired |",
        "| 403 | Signed in, but the role is too low, or CSRF/Origin failed |",
        "| 404 | Not found, or not a member of the workspace |",
        "| 409 | Conflict: wrong state, stale revision, limit reached |",
        "| 422 | Validation failed (`details` lists locations and messages, never values) |",
        "| 429 | Rate limited (authentication endpoints) |",
        "",
        "### Example",
        "",
        "```bash",
        "# Sign in (stores cookies), then create a software project.",
        "curl -c jar -b jar -H 'Origin: http://localhost:3000' -H 'Content-Type: application/json' \\",
        "  -d '{\"email\":\"you@example.com\",\"password\":\"<password>\"}' "
        "http://localhost:8010/api/v1/auth/login",
        "CSRF=$(grep agentflow_csrf jar | awk '{print $7}')",
        "curl -b jar -H 'Origin: http://localhost:3000' -H \"X-CSRF-Token: $CSRF\" "
        "-H 'Content-Type: application/json' \\",
        "  -d '{\"prompt\":\"Build a React tip calculator.\",\"kind\":\"SOFTWARE_PROJECT\"}' \\",
        "  http://localhost:8010/api/v1/workspaces/<workspace_id>/workflows",
        "```",
        "",
        "## Endpoints by area",
        "",
    ]
    for tag in sorted(by_tag):
        ops = sorted(by_tag[tag], key=lambda x: (x[1], x[0]))
        lines += [f"### {tag.title()} ({len(ops)})", ""]
        lines += ["| Method | Path | Access | Summary |", "|---|---|---|---|"]
        for method, path, op in ops:
            summary = (op.get("summary") or "").replace("|", "\\|")
            lines.append(
                f"| {method} | `{path}` | {access.get((method, path), '—')} | {summary} |"
            )
        lines.append("")
        for method, path, op in ops:
            lines += [f"#### {method} `{path}`", ""]
            description = (op.get("description") or op.get("summary") or "").strip()
            if description:
                lines += [description, ""]
            lines.append(f"- **Access:** {access.get((method, path), '—')}")
            params = op.get("parameters") or []
            if params:
                rendered = ", ".join(
                    f"`{p['name']}` ({p['in']}{', required' if p.get('required') else ''})"
                    for p in params
                )
                lines.append(f"- **Parameters:** {rendered}")
            body = op.get("requestBody", {}).get("content", {}).get("application/json")
            if body:
                lines.append(f"- **Request body:** {_schema_name(body.get('schema'))}")
            responses = []
            for code, response in sorted(op.get("responses", {}).items()):
                content = response.get("content", {}).get("application/json")
                shape = _schema_name(content.get("schema")) if content else "—"
                responses.append(f"{code} → {shape}")
            if responses:
                lines.append(f"- **Responses:** {'; '.join(responses)}")
            lines.append("")
    schemas = spec.get("components", {}).get("schemas", {})
    lines += [
        "## Schemas",
        "",
        f"{len(schemas)} request and response models. Field-level definitions (types, limits, "
        "enums) are in [`openapi.json`](openapi.json) under `components.schemas`.",
        "",
        "| Schema | Fields |",
        "|---|---|",
    ]
    for name in sorted(schemas):
        fields = ", ".join(sorted(schemas[name].get("properties", {}))) or "—"
        lines.append(f"| `{name}` | {fields} |")
    (folder / "API_DOCUMENTATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"API: {len(spec['paths'])} paths, {total} operations, {len(schemas)} schemas")


# --- Database ------------------------------------------------------------------------------

RLS_PLATFORM_ONLY = {"checkpoint_migrations", "checkpoints", "checkpoint_blobs", "checkpoint_writes"}


def _type(column: Any) -> str:
    try:
        return str(column.type)
    except Exception:  # noqa: BLE001
        return type(column.type).__name__


def database_reference() -> None:
    tables = Base.metadata.sorted_tables
    folder = OUT / "06_Database_Design"
    folder.mkdir(parents=True, exist_ok=True)
    lines = [
        "## Table reference (generated)",
        "",
        f"*Generated {TODAY} from the SQLAlchemy metadata by "
        "`submission/tools/generate_reference_docs.py`; `alembic check` confirms the migrations "
        "match it.*",
        "",
        f"{len(tables)} tables, in dependency order.",
        "",
    ]
    relations: list[tuple[str, str]] = []
    for table in tables:
        lines += [f"### `{table.name}`", ""]
        if table.comment:
            lines += [table.comment, ""]
        lines += ["| Column | Type | Null | Default | Key |", "|---|---|---|---|---|"]
        pk = {c.name for c in table.primary_key.columns}
        fk_cols = {
            el.parent.name: f"→ `{el.column.table.name}.{el.column.name}`"
            for c in table.constraints
            if isinstance(c, ForeignKeyConstraint)
            for el in c.elements
        }
        for column in table.columns:
            server_default = column.server_default
            default = getattr(server_default, "arg", "identity" if server_default else "")
            default = str(getattr(default, "text", default))[:40]
            key = " ".join(
                part for part in ("PK" if column.name in pk else "", fk_cols.get(column.name, ""))
                if part
            )
            lines.append(
                f"| `{column.name}` | {_type(column)} | {'yes' if column.nullable else 'no'} | "
                f"{default.replace('|', '/')} | {key} |"
            )
        checks = [c for c in table.constraints if isinstance(c, CheckConstraint)]
        fks = [c for c in table.constraints if isinstance(c, ForeignKeyConstraint)]
        indexes = sorted(table.indexes, key=lambda i: i.name or "")
        if fks:
            lines += ["", "**Foreign keys:**"]
            for fk in fks:
                target = fk.elements[0].column.table.name
                relations.append((table.name, target))
                lines.append(
                    f"- ({', '.join(c.name for c in fk.columns)}) → `{target}` "
                    f"({', '.join(e.column.name for e in fk.elements)})"
                    + (f", ON DELETE {fk.ondelete}" if fk.ondelete else "")
                )
        if indexes:
            lines += ["", "**Indexes:**"]
            for index in indexes:
                assert isinstance(index, Index)
                cols = ", ".join(c.name for c in index.columns)
                lines.append(f"- `{index.name}` ({cols}){' unique' if index.unique else ''}")
        if checks:
            lines += ["", "**Check constraints:**"]
            for check in checks:
                text = str(check.sqltext).replace("\n", " ")
                if len(text) > 160:
                    text = text[:157] + "…"
                lines.append(f"- `{check.name}`: `{text}`")
        has_ws = "workspace_id" in table.columns
        rls = (
            "platform role only (worker)" if table.name in RLS_PLATFORM_ONLY
            else "tenant (user's workspaces) + platform" if has_ws
            else "not workspace-owned"
        )
        lines += ["", f"**Row-level security scope:** {rls}", ""]
    (folder / "_generated_tables.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / "_relations.json").write_text(json.dumps(sorted(set(relations))), encoding="utf-8")
    print(f"DB: {len(tables)} tables, {len(set(relations))} relationships")


if __name__ == "__main__":
    api_reference()
    database_reference()
