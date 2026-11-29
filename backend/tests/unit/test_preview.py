"""Live preview helpers (ADR-0078): finding the app, reading the port, cleaning up on failure."""

import subprocess
import uuid
from pathlib import Path

import pytest

from app.sandbox.preview import PreviewError, PreviewRunner, _parse_port, find_app_module, names_for
from app.sandbox.runner import DockerSandbox


def _write(root: Path, files: dict[str, str]) -> Path:
    for path, content in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(content)
    return root


def test_the_app_module_is_the_fastapi_main_under_src(tmp_path: Path) -> None:
    _write(tmp_path, {"src/shop/main.py": "from fastapi import FastAPI\napp = FastAPI()\n"})
    assert find_app_module(tmp_path) == "shop.main"
    assert find_app_module(_write(tmp_path / "b", {"src/tool/main.py": "print(1)\n"})) is None
    assert find_app_module(_write(tmp_path / "c", {"src/bad-name/main.py": "FastAPI()"})) is None


def test_the_port_comes_from_the_localhost_mapping_only() -> None:
    assert _parse_port("127.0.0.1:49153\n") == 49153
    assert _parse_port("0.0.0.0:49153\n[::]:49153\n") is None
    assert _parse_port("") is None


def test_names_derive_from_the_preview_id(tmp_path: Path) -> None:
    preview_id = uuid.UUID("12345678123456781234567812345678")
    names = names_for(preview_id, tmp_path)
    assert names.app == "agentflow-prv-1234567812345678"
    assert names.gateway == names.app + "-gw" and names.network == names.app
    assert names.folder == tmp_path / names.app


class _FailingDocker(DockerSandbox):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[str, ...]] = []

    def ensure_image(self, image: str) -> None:
        return None

    def _quick(self, *args: str) -> subprocess.CompletedProcess[str]:
        self.calls.append(args)
        failed = args[:2] == ("run", "--detach") and "-gw" in args[3]
        return subprocess.CompletedProcess(list(args), 1 if failed else 0, "", "")


def test_a_failed_start_removes_what_it_created(tmp_path: Path) -> None:
    project = _write(tmp_path / "p", {"src/shop/main.py": "app = FastAPI()\n"})
    docker = _FailingDocker()
    preview_id = uuid.uuid4()
    with pytest.raises(PreviewError) as failed:
        PreviewRunner(docker, temp_root=tmp_path).start(preview_id, project)
    assert failed.value.code == "PREVIEW_START_FAILED"
    names = names_for(preview_id, tmp_path)
    assert ("rm", "--force", names.gateway, names.app) in docker.calls
    assert ("network", "rm", names.network) in docker.calls
    assert not names.folder.exists()
