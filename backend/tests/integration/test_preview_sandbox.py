"""Live previews (Step 9.34, ADR-0078) with real Docker: the generated app is served on a
127.0.0.1 port, cannot reach the internet or the host, and stopping removes everything.

Needs Docker and the image from `scripts/sandbox.ps1 build`; skipped otherwise.
"""

import subprocess
import urllib.request
import uuid
from pathlib import Path

import pytest

from app.agents.specialists import _MOCK_INDEX_HTML, _MOCK_WEB_APP
from app.sandbox.preview import PREVIEW_IMAGE, PreviewError, PreviewRunner, names_for
from tests.integration.test_sandbox import _image_ready

pytestmark = [
    pytest.mark.integration,
    pytest.mark.sandbox,
    pytest.mark.skipif(not _image_ready(PREVIEW_IMAGE), reason="web sandbox image missing"),
]

FILES = {
    "src/mock_app/__init__.py": "",
    "src/mock_app/main.py": _MOCK_WEB_APP,
    "static/index.html": _MOCK_INDEX_HTML,
}
PROBE = (
    "import socket, urllib.request\n"
    "try:\n"
    "    urllib.request.urlopen('http://example.com', timeout=5)\n"
    "    print('internet:reached')\n"
    "except Exception:\n"
    "    print('internet:blocked')\n"
    "try:\n"
    "    socket.create_connection(('host.docker.internal', 80), timeout=5)\n"
    "    print('host:reached')\n"
    "except Exception:\n"
    "    print('host:blocked')\n"
)


def _project(tmp_path: Path, files: dict[str, str]) -> Path:
    root = tmp_path / "project"
    for path, content in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    return root


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (test helper: the docker CLI on PATH)
        ["docker", *args],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_a_preview_serves_the_app_without_internet_or_host_access(tmp_path: Path) -> None:
    runner = PreviewRunner(temp_root=tmp_path / "tmp")
    (tmp_path / "tmp").mkdir()
    preview_id = uuid.uuid4()
    names = names_for(preview_id, tmp_path / "tmp")
    try:
        port = runner.start(preview_id, _project(tmp_path, FILES))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as page:  # noqa: S310
            assert page.status == 200 and b"<html" in page.read().lower()

        probe = _docker("exec", names.app, "python", "-c", PROBE)
        assert "internet:blocked" in probe.stdout and "host:blocked" in probe.stdout, probe.stdout
    finally:
        runner.stop(preview_id)
    assert _docker("ps", "--all", "--quiet", "--filter", f"name={names.app}").stdout.strip() == ""
    assert _docker("network", "ls", "--quiet", "--filter", f"name={names.network}").stdout == ""
    assert not names.folder.exists()


def test_a_project_without_a_web_app_is_refused(tmp_path: Path) -> None:
    with pytest.raises(PreviewError) as refused:
        PreviewRunner(temp_root=tmp_path).start(
            uuid.uuid4(), _project(tmp_path, {"README.md": "# x\n"})
        )
    assert refused.value.code == "NO_WEB_APP"
