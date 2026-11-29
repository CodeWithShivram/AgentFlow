"""Stack profiles (ADR-0048): the curated stacks a software project may use.

A profile fixes the language runtime and the only third-party dependencies a generated project
may declare, because generated code is checked in prebuilt, offline sandbox images (ADR-0046,
Step 9.4) that contain exactly these packages. Its shared files (manifests) must each be owned
by exactly one task, so parallel tasks never edit them concurrently. Changing a profile's
dependencies means a new profile id, never an edit, so confirmed plans stay reproducible.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class StackProfile:
    id: str
    title: str
    language: str
    runtime: str
    # Third-party packages a project may depend on (names only; versions are the image's).
    dependencies: tuple[str, ...]
    # Files every project of this profile has, each owned by exactly one task.
    shared_files: tuple[str, ...]
    # The locally built sandbox image that checks this profile (ADR-0050).
    image: str
    # Layout conventions the planner and agents follow, and the checks rely on.
    conventions: str
    # The integration checks (ADR-0051): (name, fixed command) pairs run in `image`.
    checks: tuple[tuple[str, tuple[str, ...]], ...]
    # Folders tests go in.
    test_paths: tuple[str, ...]
    # Web profiles (ADR-0057): the check that renders the page, and the file it leaves in the
    # project copy (a screenshot) for the platform to keep as a UI preview.
    preview: tuple[str, str] | None = None
    # Capabilities project tasks of this profile may require (besides the Developer's).
    extra_task_skills: tuple[str, ...] = ()
    # Minimal working versions of key files (ADR-0061), given to the tasks whose scope covers
    # them. `<package>` stands for the project's package folder under src/.
    starter_files: tuple[tuple[str, str], ...] = ()


# The image's preinstalled dependencies, linked into the throwaway copy of the project.
_LINK_DEPS = "ln -sfn /opt/deps/node_modules node_modules"

_PYTEST_COMMAND = "PYTHONPATH=src:. python -m pytest -q -p no:cacheprovider --import-mode=importlib"


# Starter files of the web profile (ADR-0061): the structure the web and ui checks need.
_WEB_STARTER_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>App name</title>
  <link rel="stylesheet" href="styles.css">
  <script src="app.js" defer></script>
</head>
<body>
  <header><h1>App name</h1></header>
  <main id="app" aria-live="polite"><p>Loading...</p></main>
</body>
</html>
"""
_WEB_STARTER_MAIN = """from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

# src/<package>/main.py -> the project root, whatever the working directory is.
STATIC_DIR = Path(__file__).resolve().parents[2] / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup: create the database tables, then sample data while the store is empty.
    yield


app = FastAPI(title="App name", lifespan=lifespan)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Define every /api route above this line: the static mount catches all other paths.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
"""

_WEB_STARTER_TEST = """from fastapi.testclient import TestClient

from <package>.main import app


def test_health() -> None:
    # `with` runs the app's lifespan startup, so tables exist before any request.
    with TestClient(app) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
"""

# Starter files of the command-line profile (ADR-0072).
_CLI_STARTER_MAIN = """\"\"\"Command-line entry point: python -m <package>.\"\"\"

import argparse


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="<package>", description="What the tool does.")
    parser.parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""
_CLI_STARTER_TEST = """from <package>.__main__ import main


def test_runs_without_arguments() -> None:
    assert main([]) == 0
"""

# The React profile (ADR-0079): each preinstalled package is linked into a real node_modules
# folder of the copy, so Vite and Vitest can write their caches there (the image is read-only).
_REACT_DEPS = (
    "mkdir -p node_modules && ln -sfn /opt/deps/node_modules/* /opt/deps/node_modules/.bin "
    "node_modules/"
)
_REACT_BUILD = "vite build --outDir /tmp/dist --emptyOutDir"
# The image's versions (infrastructure/sandbox/node-24-react/package-lock.json).
_REACT_STARTER_PACKAGE = """{
  "name": "react-app",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "test": "vitest run",
    "typecheck": "tsc -p . --noEmit"
  },
  "dependencies": {
    "react": "19.3.1",
    "react-dom": "19.3.1"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "8.0.0",
    "@testing-library/react": "16.3.3",
    "@testing-library/user-event": "14.6.13",
    "@types/react": "19.3.3",
    "@types/react-dom": "19.3.0",
    "@vitejs/plugin-react": "6.3.0",
    "jsdom": "31.0.1",
    "typescript": "7.0.2",
    "vite": "8.4.0",
    "vitest": "5.1.2"
  }
}
"""
_REACT_STARTER_TSCONFIG = """{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noEmit": true,
    "skipLibCheck": true,
    "types": ["vite/client"]
  },
  "include": ["src", "tests", "vite.config.ts"]
}
"""
_REACT_STARTER_VITE = """import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.{ts,tsx}"],
    setupFiles: ["tests/setup.ts"],
  },
});
"""
_REACT_STARTER_HTML = """<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>App</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
"""
_REACT_STARTER_MAIN = """import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
"""
_REACT_STARTER_APP = """import { useState } from "react";

export function App() {
  const [count, setCount] = useState(0);
  return (
    <main>
      <h1>App</h1>
      <button type="button" onClick={() => setCount(count + 1)}>
        Clicked {count} times
      </button>
    </main>
  );
}
"""
_REACT_STARTER_ENV = """/// <reference types="vite/client" />
"""
_REACT_STARTER_CSS = """body {
  font-family: system-ui, sans-serif;
  margin: 0 auto;
  max-width: 960px;
  padding: 1rem;
}
"""
_REACT_STARTER_SETUP = """import "@testing-library/jest-dom/vitest";
"""
_REACT_STARTER_TEST = """import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";

describe("App", () => {
  it("shows the heading and counts clicks", async () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: "App" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /clicked 0 times/i }));
    expect(screen.getByRole("button", { name: /clicked 1 times/i })).toBeInTheDocument();
  });
});
"""

PROFILES: dict[str, StackProfile] = {
    profile.id: profile
    for profile in (
        StackProfile(
            id="python-3.12",
            title="Python 3.12 (FastAPI, pytest)",
            language="python",
            runtime="Python 3.12",
            dependencies=("fastapi", "pydantic", "httpx", "uvicorn", "sqlalchemy", "pytest"),
            shared_files=("pyproject.toml", "README.md"),
            test_paths=("tests/",),
            conventions=(
                "Put the package in src/<package>/ (with __init__.py) and all tests in "
                "tests/; tests "
                "import the package by name. Checks run with PYTHONPATH=src. No build step. "
                "A command-line tool's entry point is src/<package>/__main__.py with a "
                "main(argv) function (python -m <package>), which tests call directly."
            ),
            image="agentflow-sandbox/python-3.12:1",
            starter_files=(
                ("src/<package>/__main__.py", _CLI_STARTER_MAIN),
                ("tests/test_cli.py", _CLI_STARTER_TEST),
            ),
            checks=(
                ("compile", ("python", "-m", "compileall", "-q", ".")),
                (
                    "tests",
                    (
                        "sh",
                        "-c",
                        "PYTHONPATH=src:. python -m pytest -q -p no:cacheprovider"
                        " --import-mode=importlib",
                    ),
                ),
            ),
        ),
        StackProfile(
            id="python-3.12-web",
            title="Python 3.12 web app (FastAPI + HTML/CSS/JS frontend)",
            language="python",
            runtime="Python 3.12",
            dependencies=("fastapi", "pydantic", "httpx", "uvicorn", "sqlalchemy", "pytest"),
            shared_files=("pyproject.toml", "README.md"),
            test_paths=("tests/",),
            conventions=(
                "Backend: src/<package>/ (with __init__.py) and src/<package>/main.py defining "
                "app = FastAPI(); API routes under /api/...; mount the UI last with "
                "app.mount('/', StaticFiles(directory='static', html=True), name='static'). "
                "Frontend: static/index.html, static/styles.css, static/app.js - plain HTML, CSS "
                "and JavaScript, no frameworks, no build step, no external URLs; it calls the API "
                "with fetch on relative URLs. UI tasks own static/ and require ui_development; "
                "backend and tests tasks require code_generation. Tests in tests/ use FastAPI's "
                "TestClient and import the package by name. Checks run with PYTHONPATH=src from "
                "the project root, so directory='static' resolves. Create database tables and "
                "sample data in the app's lifespan startup, and open tests with "
                "`with TestClient(app) as client:` so that startup runs first."
            ),
            image="agentflow-sandbox/python-3.12-web:1",
            checks=(
                ("compile", ("python", "-m", "compileall", "-q", ".")),
                ("tests", ("sh", "-c", _PYTEST_COMMAND)),
                ("web", ("python", "/opt/agentflow/checks/web_static_check.py")),
                ("ui", ("python", "/opt/agentflow/checks/ui_smoke.py")),
            ),
            preview=("ui", ".agentflow/ui-preview.png"),
            extra_task_skills=("ui_development",),
            starter_files=(
                ("static/index.html", _WEB_STARTER_HTML),
                ("src/<package>/main.py", _WEB_STARTER_MAIN),
                ("tests/test_api.py", _WEB_STARTER_TEST),
            ),
        ),
        StackProfile(
            id="node-24-typescript",
            title="Node.js 24 with TypeScript (Express, Vitest)",
            language="typescript",
            runtime="Node.js 24",
            dependencies=(
                "express",
                "zod",
                "typescript",
                "vitest",
                "@types/node",
                "@types/express",
            ),
            shared_files=("package.json", "tsconfig.json", "README.md"),
            test_paths=("tests/",),
            conventions=(
                "Put sources in src/ and tests in tests/ (*.test.ts, importing ../src/...). "
                'package.json uses "type": "module"; tsconfig.json includes src and tests.'
            ),
            image="agentflow-sandbox/node-24-typescript:1",
            checks=(
                ("typecheck", ("sh", "-c", f"{_LINK_DEPS} && tsc -p . --noEmit")),
                ("tests", ("sh", "-c", f"{_LINK_DEPS} && vitest run")),
            ),
        ),
        StackProfile(
            id="node-24-react",
            title="React website (Vite + React + TypeScript, Vitest)",
            language="typescript",
            runtime="Node.js 24",
            dependencies=(
                "react",
                "react-dom",
                "vite",
                "@vitejs/plugin-react",
                "typescript",
                "vitest",
                "jsdom",
                "@testing-library/react",
                "@testing-library/jest-dom",
                "@testing-library/user-event",
                "@types/react",
                "@types/react-dom",
            ),
            shared_files=("package.json", "tsconfig.json", "vite.config.ts", "README.md"),
            test_paths=("tests/",),
            conventions=(
                "A browser-only single-page app (no backend server): index.html at the root "
                "loads src/main.tsx, which renders <App /> from src/App.tsx (export function "
                "App). Components live in src/ (.tsx), styles in src/styles.css; no external "
                "URLs or CDNs. Data the app shows lives in src/ (sample records in a module, "
                "state with React hooks; localStorage for anything people add). Tests in "
                "tests/*.test.tsx use Vitest with jsdom and Testing Library, importing ../src/...; "
                "tests/setup.ts imports '@testing-library/jest-dom/vitest'. package.json uses "
                '"type": "module" with the preinstalled versions. UI tasks own src/ and require '
                "ui_development; the setup task owns the shared files and index.html."
            ),
            image="agentflow-sandbox/node-24-react:1",
            checks=(
                ("typecheck", ("sh", "-c", f"{_REACT_DEPS} && tsc -p . --noEmit")),
                ("tests", ("sh", "-c", f"{_REACT_DEPS} && vitest run")),
                ("build", ("sh", "-c", f"{_REACT_DEPS} && {_REACT_BUILD}")),
                (
                    "ui",
                    (
                        "sh",
                        "-c",
                        f"{_REACT_DEPS} && {_REACT_BUILD} --logLevel error && python "
                        "/opt/agentflow/checks/ui_smoke.py --dist /tmp/dist --html index.html "
                        "--page src/App.tsx",
                    ),
                ),
            ),
            preview=("ui", ".agentflow/ui-preview.png"),
            extra_task_skills=("ui_development",),
            starter_files=(
                ("package.json", _REACT_STARTER_PACKAGE),
                ("tsconfig.json", _REACT_STARTER_TSCONFIG),
                ("vite.config.ts", _REACT_STARTER_VITE),
                ("index.html", _REACT_STARTER_HTML),
                ("src/main.tsx", _REACT_STARTER_MAIN),
                ("src/App.tsx", _REACT_STARTER_APP),
                ("src/styles.css", _REACT_STARTER_CSS),
                ("src/vite-env.d.ts", _REACT_STARTER_ENV),
                ("tests/setup.ts", _REACT_STARTER_SETUP),
                ("tests/App.test.tsx", _REACT_STARTER_TEST),
            ),
        ),
    )
}

# Profiles with a browser UI: planned user flows, screenshots and live previews (ADR-0062,
# ADR-0078, ADR-0079).
BROWSER_PROFILES = frozenset(p.id for p in PROFILES.values() if p.preview is not None)
