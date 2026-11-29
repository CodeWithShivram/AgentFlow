"""Sweeping sandbox leftovers (ADR-0075, ADR-0078): only old, platform-named containers,
preview networks and folders."""

import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.sandbox.runner import DockerSandbox, SandboxUnavailableError, sweep_leftovers

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


class FakeDocker(DockerSandbox):
    """`listing` lines start with `ctr ` (containers) or `net ` (networks)."""

    def __init__(self, listing: str, *, unavailable: bool = False) -> None:
        super().__init__()
        self.listing, self.unavailable = listing, unavailable
        self.removed: list[str] = []

    def _quick(self, *args: str) -> subprocess.CompletedProcess[str]:
        if self.unavailable:
            raise SandboxUnavailableError("DOCKER_UNAVAILABLE")
        if args[0] == "rm" or args[:2] == ("network", "rm"):
            self.removed.append(args[-1])
            return subprocess.CompletedProcess(list(args), 0, "", "")
        # `docker ps` and `docker network ls` filter by name; the fake matches the prefix.
        prefix = args[args.index("--filter") + 1].removeprefix("name=")
        kind = "net " if args[0] == "network" else "ctr "
        lines = [
            line.removeprefix(kind)
            for line in self.listing.splitlines()
            if line.startswith(kind) and prefix in line
        ]
        return subprocess.CompletedProcess(list(args), 0, "\n".join(lines), "")


def _folder(root: Path, name: str, age: timedelta) -> Path:
    folder = root / name
    (folder / "work").mkdir(parents=True)
    (folder / "work" / "file.txt").write_text("x")
    stamp = (NOW - age).timestamp()
    os.utime(folder, (stamp, stamp))
    return folder


def test_old_platform_leftovers_are_removed_and_nothing_else(tmp_path: Path) -> None:
    docker = FakeDocker(
        "ctr aaa\tagentflow-sbx-1\t2026-11-28 08:00:00 +0000 UTC\n"  # 4 h old: removed
        "ctr bbb\tagentflow-sbx-2\t2026-11-28 11:30:00 +0000 UTC\n"  # 30 min: kept
        "ctr ccc\tsomething-else\t2026-11-01 08:00:00 +0000 UTC\n"  # not ours: kept
        "ctr ddd\tagentflow-prv-1-gw\t2026-11-28 07:00:00 +0000 UTC\n"  # old preview: removed
        "net eee\tagentflow-prv-1\t2026-11-28 07:00:00.123456789 +0000 UTC\n"  # removed
        "net fff\tagentflow-prv-2\t2026-11-28 11:55:00.5 +0000 UTC\n"  # fresh: kept
    )
    old = _folder(tmp_path, "agentflow-sbx-old", timedelta(hours=5))
    package = _folder(tmp_path, "agentflow-pkg-old", timedelta(days=1))
    preview = _folder(tmp_path, "agentflow-prv-old", timedelta(hours=3))
    fresh = _folder(tmp_path, "agentflow-sbx-new", timedelta(minutes=10))
    foreign = _folder(tmp_path, "someone-else", timedelta(days=9))

    removed = sweep_leftovers(docker, temp_root=tmp_path, now=NOW)

    assert removed == {"sandbox_containers": 2, "sandbox_folders": 3, "sandbox_networks": 1}
    assert docker.removed == ["aaa", "ddd", "eee"]
    assert not old.exists() and not package.exists() and not preview.exists()
    assert fresh.exists() and foreign.exists()


def test_without_docker_only_folders_are_swept(tmp_path: Path) -> None:
    old = _folder(tmp_path, "agentflow-sbx-old", timedelta(hours=3))
    removed = sweep_leftovers(FakeDocker("", unavailable=True), temp_root=tmp_path, now=NOW)
    assert removed == {"sandbox_containers": 0, "sandbox_folders": 1, "sandbox_networks": 0}
    assert not old.exists()
