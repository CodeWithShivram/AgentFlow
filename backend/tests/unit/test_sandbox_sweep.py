"""Sweeping sandbox leftovers (ADR-0075): only old, platform-named containers and folders."""

import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.sandbox.runner import DockerSandbox, SandboxUnavailableError, sweep_leftovers

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


class FakeDocker(DockerSandbox):
    def __init__(self, listing: str, *, unavailable: bool = False) -> None:
        super().__init__()
        self.listing, self.unavailable = listing, unavailable
        self.removed: list[str] = []

    def _quick(self, *args: str) -> subprocess.CompletedProcess[str]:
        if self.unavailable:
            raise SandboxUnavailableError("DOCKER_UNAVAILABLE")
        if args[0] == "rm":
            self.removed.append(args[-1])
            return subprocess.CompletedProcess(list(args), 0, "", "")
        return subprocess.CompletedProcess(list(args), 0, self.listing, "")


def _folder(root: Path, name: str, age: timedelta) -> Path:
    folder = root / name
    (folder / "work").mkdir(parents=True)
    (folder / "work" / "file.txt").write_text("x")
    stamp = (NOW - age).timestamp()
    os.utime(folder, (stamp, stamp))
    return folder


def test_old_platform_leftovers_are_removed_and_nothing_else(tmp_path: Path) -> None:
    docker = FakeDocker(
        "aaa\tagentflow-sbx-1\t2026-11-28 08:00:00 +0000 UTC\n"  # 4 h old: removed
        "bbb\tagentflow-sbx-2\t2026-11-28 11:30:00 +0000 UTC\n"  # 30 min: kept
        "ccc\tsomething-else\t2026-11-01 08:00:00 +0000 UTC\n"  # not ours: kept
    )
    old = _folder(tmp_path, "agentflow-sbx-old", timedelta(hours=5))
    package = _folder(tmp_path, "agentflow-pkg-old", timedelta(days=1))
    fresh = _folder(tmp_path, "agentflow-sbx-new", timedelta(minutes=10))
    foreign = _folder(tmp_path, "someone-else", timedelta(days=9))

    removed = sweep_leftovers(docker, temp_root=tmp_path, now=NOW)

    assert removed == {"sandbox_containers": 1, "sandbox_folders": 2}
    assert docker.removed == ["aaa"]
    assert not old.exists() and not package.exists()
    assert fresh.exists() and foreign.exists()


def test_without_docker_only_folders_are_swept(tmp_path: Path) -> None:
    old = _folder(tmp_path, "agentflow-sbx-old", timedelta(hours=3))
    removed = sweep_leftovers(FakeDocker("", unavailable=True), temp_root=tmp_path, now=NOW)
    assert removed == {"sandbox_containers": 0, "sandbox_folders": 1} and not old.exists()
