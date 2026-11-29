"""The React website profile (Step 9.35, ADR-0079) against the real node-24-react sandbox image:
the starter project passes every check (typecheck, tests, build, browser) and leaves a
screenshot; a type error fails the typecheck; the live preview serves the built site.

Needs Docker and the images from `scripts/sandbox.ps1 build`; skipped otherwise.
"""

import json
import urllib.request
import uuid
from pathlib import Path

import pytest

from app.projects.profiles import PROFILES
from app.sandbox.preview import PREVIEW_IMAGE, REACT_IMAGE, PreviewRunner
from app.sandbox.runner import DockerSandbox
from tests.integration.test_sandbox import _image_ready

pytestmark = [
    pytest.mark.integration,
    pytest.mark.sandbox,
    pytest.mark.skipif(
        not (_image_ready(REACT_IMAGE) and _image_ready(PREVIEW_IMAGE)),
        reason="React or web sandbox image missing",
    ),
]

REACT = PROFILES["node-24-react"]
FLOWS = [
    {
        "name": "Count clicks",
        "steps": [
            {"action": "click", "target": "Clicked 0 times"},
            {"action": "expect_text", "target": "Clicked 1 times"},
        ],
    }
]


def _project(tmp_path: Path, changes: dict[str, str] | None = None) -> Path:
    root = tmp_path / "project"
    files = {path: content for path, content in REACT.starter_files}
    files["README.md"] = "# App\n"
    files.update(changes or {})
    for path, content in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return root


def test_the_starter_project_passes_every_check_with_a_screenshot(tmp_path: Path) -> None:
    project = _project(tmp_path)
    sandbox = DockerSandbox()
    results = {}
    for name, command in REACT.checks:
        browser = REACT.preview is not None and REACT.preview[0] == name
        result = sandbox.run(
            REACT.image,
            project,
            command,
            collect=[REACT.preview[1], ".agentflow/flow-1.png"]
            if browser and REACT.preview
            else [],
            inputs={".agentflow/ui-flows.json": json.dumps(FLOWS).encode()} if browser else None,
        )
        results[name] = result
        assert result.succeeded, f"{name} failed:\n{result.output}"
    ui = results["ui"]
    assert "1 planned user flow(s) passed" in ui.output
    assert ui.files[".agentflow/ui-preview.png"].startswith(b"\x89PNG")
    assert ui.files[".agentflow/flow-1.png"].startswith(b"\x89PNG")


def test_a_type_error_fails_the_typecheck(tmp_path: Path) -> None:
    app = 'export function App() {\n  const n: number = "x";\n  return <p>{n}</p>;\n}\n'
    broken = _project(tmp_path, {"src/App.tsx": app})
    name, command = REACT.checks[0]
    assert name == "typecheck"
    result = DockerSandbox().run(REACT.image, broken, command)
    assert not result.succeeded and "src/App.tsx" in result.output


def test_a_react_preview_serves_the_built_site(tmp_path: Path) -> None:
    (tmp_path / "tmp").mkdir()
    runner = PreviewRunner(temp_root=tmp_path / "tmp")
    preview_id = uuid.uuid4()
    try:
        port = runner.start(preview_id, _project(tmp_path), "node-24-react")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as page:  # noqa: S310
            body = page.read().decode()
        assert page.status == 200 and '<div id="root">' in body and "/assets/" in body
    finally:
        runner.stop(preview_id)


def test_a_missing_text_names_what_the_page_shows_instead(tmp_path: Path) -> None:
    """A flow expecting another value is told what the page shows, so rework sees the mismatch."""
    flows = [
        {
            "name": "Count",
            "steps": [
                {"action": "click", "target": "Clicked 0 times"},
                {"action": "expect_text", "target": "Clicked 5 times"},
            ],
        }
    ]
    name, command = REACT.checks[3]
    assert name == "ui"
    result = DockerSandbox().run(
        REACT.image,
        _project(tmp_path),
        command,
        inputs={".agentflow/ui-flows.json": json.dumps(flows).encode()},
    )
    assert not result.succeeded
    assert "the text 'Clicked 5 times' did not appear; the page shows 'Clicked 1 times'" in (
        result.output
    )


def test_css_imports_type_check_without_a_vite_env_file(tmp_path: Path) -> None:
    project = _project(tmp_path)
    (project / "src" / "vite-env.d.ts").unlink()
    name, command = REACT.checks[0]
    result = DockerSandbox().run(REACT.image, project, command)
    assert result.succeeded, result.output
