"""AgentFlow platform check (ADR-0057): a headless-browser smoke test of a project's web UI.

Baked into the python-3.12-web and node-24-react sandbox images; generated code never supplies or
changes it. Run in the project root (/work), offline. It starts the FastAPI app found at
src/<package>/main.py (`app`) with uvicorn on 127.0.0.1 (or, with `--dist <folder>`, serves a
built single-page app from that folder, ADR-0079), opens / in headless Chromium, and fails
on JavaScript errors, failed requests, missing accessibility basics, or a first page whose data
APIs all return nothing (projects ship with sample data, ADR-0060). Then it runs the planned
user flows from .agentflow/ui-flows.json, written by the platform (ADR-0062): click a button or
link by its visible name, fill a field by its label, expect a visible text. It always tries to save a
full-page screenshot to .agentflow/ui-preview.png for the platform to show. Messages name the
files involved (static/... or src/...; `--html` and `--page` name them for other layouts) so
integration rework can reach the task that owns them.
"""

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
PORT = 8123
BASE = f"http://127.0.0.1:{PORT}"
SCREENSHOT = ROOT / ".agentflow" / "ui-preview.png"
FLOWS = ROOT / ".agentflow" / "ui-flows.json"
STEP_TIMEOUT_MS = 5_000
# The page's HTML document and the file with its controls, named in messages (set in main).
HTML = "static/index.html"
PAGE = "static/index.html"
DIST: Path | None = None
LABEL_CHECK = """
() => Array.from(document.querySelectorAll('input, select, textarea'))
  .filter(el => !['hidden', 'submit', 'button', 'reset', 'image'].includes((el.type || '').toLowerCase()))
  .filter(el => {
    if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')) return false;
    if (el.closest('label')) return false;
    return !(el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`));
  })
  .map(el => el.outerHTML.slice(0, 120))
"""


def find_app() -> str | None:
    for main in sorted((ROOT / "src").glob("*/main.py")):
        if "FastAPI(" in main.read_text(encoding="utf-8", errors="replace"):
            return f"{main.parent.name}.main:app"
    return None


def source_for(url: str) -> str:
    """The project file a page URL most likely comes from (static/<path>), for attribution."""
    if DIST is not None:
        # Built bundles have generated names: the page's source file is the useful pointer.
        return PAGE if url.startswith(BASE) else url
    path = urlparse(url).path.lstrip("/") or "index.html"
    candidate = ROOT / "static" / path
    return f"static/{path}" if candidate.is_file() else url


def is_empty(value: object) -> bool:
    """An empty list, or an object whose lists are all empty (`{"items": [], "total": 0}`).
    Objects without lists (`{"status": "ok"}`) are not data and never count as empty."""
    if isinstance(value, list):
        return not value
    if isinstance(value, dict):
        lists = [v for v in value.values() if isinstance(v, list)]
        return bool(lists) and not any(lists)
    return False


def empty_data(responses: list[object]) -> list[str]:
    """The /api/ paths the page loaded with JSON data, when every one of them was empty."""
    loaded: dict[str, bool] = {}
    for response in responses:
        path = urlparse(response.url).path  # type: ignore[attr-defined]
        try:
            body = response.json()  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 (not JSON: not data)
            continue
        if isinstance(body, (list, dict)) and (isinstance(body, list) or any(isinstance(v, list) for v in body.values())):
            loaded[path] = loaded.get(path, True) and is_empty(body)
    return sorted(loaded) if loaded and all(loaded.values()) else []


DIALOG = "dialog[open], [role=dialog], [aria-modal=true]"

# Visible texts near an expected text that did not appear: the innermost elements mentioning its
# label (or their parent, when the label sits alone next to its value). They show rework what the
# page says instead, e.g. "Tip Amount: $7.50" when a flow expected "Tip Amount: $15.00".
SIMILAR_TEXT = r"""
(label) => {
  const want = label.toLowerCase();
  const clean = (el) => (el.innerText || '').trim().replace(/\s+/g, ' ');
  const found = [];
  for (const el of document.querySelectorAll('body *')) {
    let text = clean(el);
    if (!text || text.length > 120 || !text.toLowerCase().includes(want)) continue;
    if (!el.getClientRects().length) continue;
    if (Array.from(el.children).some(c => clean(c).toLowerCase().includes(want))) continue;
    if (text.length <= label.length + 2 && el.parentElement) {
      const around = clean(el.parentElement);
      if (around.length <= 120) text = around;
    }
    found.push(text);
  }
  return Array.from(new Set(found)).slice(0, 3);
}
"""


def similar_text(page: object, target: str) -> str:
    """`; the page shows 'A', 'B'` for an expected text that did not appear, or ''."""
    label = re.split(r"[\d$€£¥]", target, maxsplit=1)[0].strip(" :")
    if len(label) < 3:
        return ""
    try:
        texts = page.evaluate(SIMILAR_TEXT, label)  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 (a hint never changes the result)
        return ""
    return "; the page shows " + ", ".join(f"'{t}'" for t in texts) if texts else ""


def pick(page: object, matches: object) -> object:
    """The element a person would use: a visible match, inside an open dialog when there is one
    (a form in a modal next to a page filter with the same label). Waits up to the step timeout."""
    visible = matches.filter(visible=True)  # type: ignore[attr-defined]
    visible.first.wait_for(state="visible", timeout=STEP_TIMEOUT_MS)
    in_dialog = page.locator(DIALOG).filter(visible=True).locator(visible)  # type: ignore[attr-defined]
    return in_dialog.first if in_dialog.count() else visible.first


def run_flow(browser: object, flow: dict, watch: object, number: int = 0) -> list[str]:
    """Runs one planned flow on a fresh page; returns its problems (the first failing step)."""
    page = browser.new_page(viewport={"width": 1280, "height": 800})  # type: ignore[attr-defined]
    watch(page)  # type: ignore[operator]
    name = str(flow.get("name", "flow"))[:100]
    try:
        page.goto(f"{BASE}/", wait_until="networkidle", timeout=20_000)
        for step_number, step in enumerate(flow.get("steps", []), start=1):
            action, target = step.get("action"), str(step.get("target", ""))
            where = f"{PAGE}: UI flow '{name}' step {step_number} ({action} '{target}')"
            try:
                if action == "click":
                    # Anything a person clicks: buttons and links by their name, and checkboxes,
                    # radio buttons, tabs and menu items by their name or label.
                    clickable = page.get_by_role("button", name=target)
                    for role in ("link", "checkbox", "radio", "tab", "menuitem"):
                        clickable = clickable.or_(page.get_by_role(role, name=target))
                    control = pick(page, clickable)
                    control.click(timeout=STEP_TIMEOUT_MS)
                    try:
                        page.wait_for_load_state("networkidle", timeout=STEP_TIMEOUT_MS)
                    except Exception:  # noqa: BLE001 (a page that keeps polling still continues)
                        pass
                elif action == "fill":
                    field = pick(page, page.get_by_label(target))
                    value = str(step.get("value", ""))
                    if field.evaluate("e => e.tagName") == "SELECT":
                        # A dropdown: choose the option by its text or value, else say which exist.
                        options = field.evaluate(
                            "e => Array.from(e.options).map(o => [o.text.trim(), o.value])"
                        )
                        chosen = next(
                            (v for t, v in options if value.lower() in (t.lower(), v.lower())), None
                        )
                        if chosen is None:
                            names = ", ".join(t for t, v in options if v) or "none"
                            return [
                                f"{where}: the dropdown labelled '{target}' has no option "
                                f"'{value}' (options: {names})"
                            ]
                        field.select_option(value=chosen, timeout=STEP_TIMEOUT_MS)
                    else:
                        field.fill(value, timeout=STEP_TIMEOUT_MS)
                elif action == "expect_text":
                    page.get_by_text(target).filter(visible=True).first.wait_for(
                        state="visible", timeout=STEP_TIMEOUT_MS
                    )
                else:
                    return [f"{where}: unknown action"]
            except Exception:  # noqa: BLE001 (Playwright timeouts and missing elements)
                missing = {
                    "click": f"nothing visible to click named '{target}' (button, link, checkbox, radio, tab or menu item)",
                    "fill": f"no field labelled '{target}'",
                    "expect_text": f"the text '{target}' did not appear"
                    + (similar_text(page, target) if action == "expect_text" else ""),
                }
                return [f"{where}: {missing.get(str(action), 'step failed')}"]
        return []
    finally:
        # What the page showed at the end of the flow (or where it stopped), for people.
        if number:
            try:
                page.screenshot(path=str(ROOT / ".agentflow" / f"flow-{number}.png"))
            except Exception:  # noqa: BLE001 (a missing picture never changes the result)
                pass
        page.close()


def wait_for_port(timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", PORT)) == 0:
                return True
        time.sleep(0.25)
    return False


def main() -> int:
    global HTML, PAGE, DIST
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, help="serve this built single-page app instead")
    parser.add_argument("--html", default="static/index.html")
    parser.add_argument("--page", default="static/index.html")
    options = parser.parse_args()
    HTML, PAGE, DIST = options.html, options.page, options.dist
    if DIST is not None:
        if not (DIST / "index.html").is_file():
            print(f"FAIL the build produced no index.html (check {HTML} and vite.config.ts).")
            return 1
        module = "the built site"
        command = [sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1",
                   "--directory", str(DIST)]
        server_file = HTML
    else:
        found = find_app()
        if found is None:
            print("FAIL no FastAPI app found: src/<package>/main.py must define app = FastAPI().")
            return 1
        module = found
        command = [sys.executable, "-m", "uvicorn", module, "--host", "127.0.0.1", "--port", str(PORT)]
        server_file = f"src/{module.split('.')[0]}/main.py"
    env = {**os.environ, "PYTHONPATH": "src"}
    server = subprocess.Popen(  # noqa: S603 (fixed executable, platform-built arguments)
        command,
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    problems: list[str] = []
    api_responses: list[object] = []
    ran = 0
    try:
        if not wait_for_port(20):
            server.terminate()
            output = (server.communicate(timeout=5)[0] or "").strip().splitlines()
            print(f"FAIL the app ({module}) did not start on port {PORT}:")
            for line in output[-25:]:
                print(f"  {line}")
            return 1
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
            )

            def watch(page: object) -> None:
                """Reports JavaScript errors, failed requests and HTTP errors of a page."""
                page.on(  # type: ignore[attr-defined]
                    "console",
                    lambda m: problems.append(
                        f"{source_for(m.location.get('url', ''))}:"
                        f"{m.location.get('lineNumber', 0) + 1}: console error: {m.text[:300]}"
                    )
                    if m.type == "error"
                    else None,
                )
                page.on(  # type: ignore[attr-defined]
                    "pageerror", lambda e: problems.append(f"page JavaScript error: {str(e)[:300]}")
                )
                page.on(  # type: ignore[attr-defined]
                    "requestfailed",
                    lambda r: problems.append(f"{source_for(r.url)}: request failed ({r.failure})"),
                )
                page.on(  # type: ignore[attr-defined]
                    "response",
                    lambda r: problems.append(
                        f"{source_for(r.url)}: HTTP {r.status} for {urlparse(r.url).path}"
                    )
                    if r.status >= 400 and not r.url.endswith("/favicon.ico")
                    else None,
                )

            page = browser.new_page(viewport={"width": 1280, "height": 800})
            watch(page)
            page.on(
                "response",
                lambda r: api_responses.append(r)
                if r.request.method == "GET"
                and r.status == 200
                and urlparse(r.url).path.startswith("/api/")
                else None,
            )
            response = page.goto(f"{BASE}/", wait_until="networkidle", timeout=20_000)
            if response is None or response.status != 200:
                status = response.status if response else "no response"
                problems.append(f"{server_file}: GET / returned {status}")
            page.wait_for_timeout(500)
            if not (page.title() or "").strip():
                problems.append(f"{HTML}: the page has no <title>")
            if not page.evaluate("() => document.documentElement.getAttribute('lang')"):
                problems.append(f"{HTML}: <html> has no lang attribute")
            for element in page.evaluate(LABEL_CHECK):
                problems.append(f"{PAGE}: form control without a label: {element}")
            empty = empty_data(api_responses)
            if empty:
                problems.append(
                    f"{server_file}: the page shows no data: every API it "
                    f"loaded returned an empty list ({', '.join(empty)}). Create sample records at "
                    "startup while the store is empty, so the first run shows content."
                )
            # The preview shows the first page as people meet it, before any flow changes data.
            SCREENSHOT.parent.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOT), full_page=True)
            page.close()
            flows = json.loads(FLOWS.read_text(encoding="utf-8")) if FLOWS.is_file() else []
            for number, flow in enumerate(flows, start=1):
                problems.extend(run_flow(browser, flow, watch, number))
            ran = len(flows)
            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
    if problems:
        print(f"FAIL {len(problems)} UI problem(s) on / :")
        for problem in dict.fromkeys(problems):
            print(f"  {problem}")
        return 1
    print(
        "OK the page loads without errors, shows data, and has a title, a lang attribute and "
        f"labelled controls; {ran} planned user flow(s) passed."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
