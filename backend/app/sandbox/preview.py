"""Live previews of generated web apps (Step 9.34, ADR-0078).

A preview runs the project's FastAPI app so a person can click around it in their browser. It
keeps the sandbox's guarantees (ADR-0050) except that one port is reachable from this machine:

- The app container sits alone on an `--internal` Docker network: no route to the internet or to
  the host. It is read-only (except its copy of the project), non-root, without capabilities and
  limited like a sandbox run.
- A gateway container runs only platform code (`FORWARDER`, a TCP relay to `app:8000`). It is on
  the default bridge, publishes one port on 127.0.0.1 only, and is connected to the internal
  network as well. The project never runs in it.
- Names derive from the preview id, so stopping is idempotent and needs nothing else; the copy
  lives in a temp folder `agentflow-prv-<id>` that stopping (or the hourly sweep) removes.
"""

import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.sandbox.runner import (
    DockerSandbox,
    SandboxLimits,
    SandboxUnavailableError,
    container_user,
    copy_tree,
)

PREFIX = "agentflow-prv-"
# The gateway always runs from the web image (it has Python); the app from its profile's image.
PREVIEW_IMAGE = "agentflow-sandbox/python-3.12-web:1"
REACT_IMAGE = "agentflow-sandbox/node-24-react:1"
WEB_PROFILE = "python-3.12-web"
REACT_PROFILE = "node-24-react"
PREVIEW_PROFILES = frozenset({WEB_PROFILE, REACT_PROFILE})
APP_PORT = 8000
GATEWAY_PORT = 8080
# A React preview builds the site first (ADR-0079).
READY_TIMEOUT_SECONDS = 90.0
_PACKAGE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# The gateway's only code: accept on 8080 and relay bytes to app:8000 (and back).
FORWARDER = """
import asyncio

async def pipe(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        writer.close()

async def handle(client_reader, client_writer):
    try:
        app_reader, app_writer = await asyncio.open_connection("app", 8000)
    except Exception:
        client_writer.close()
        return
    await asyncio.gather(pipe(client_reader, app_writer), pipe(app_reader, client_writer))

async def main():
    server = await asyncio.start_server(handle, "0.0.0.0", 8080)
    async with server:
        await server.serve_forever()

asyncio.run(main())
"""


class PreviewError(Exception):
    """A preview could not start; `code` is a fixed, safe code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class PreviewNames:
    app: str
    gateway: str
    network: str
    folder: Path


def names_for(preview_id: uuid.UUID, temp_root: Path | None = None) -> PreviewNames:
    base = f"{PREFIX}{preview_id.hex[:16]}"
    root = temp_root or Path(tempfile.gettempdir())
    return PreviewNames(app=base, gateway=f"{base}-gw", network=base, folder=root / base)


def find_app_module(project: Path) -> str | None:
    """`<package>.main` for the project's FastAPI app (`src/<package>/main.py`), or None."""
    for main in sorted((project / "src").glob("*/main.py")):
        package = main.parent.name
        if not _PACKAGE.fullmatch(package) or main.is_symlink():
            continue
        try:
            if "FastAPI(" in main.read_text(encoding="utf-8", errors="replace"):
                return f"{package}.main"
        except OSError:
            continue
    return None


def app_command(profile: str, project: Path) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    """(image, extra docker run options, command) that serve the project on APP_PORT. Raises
    PreviewError("NO_WEB_APP") when the project has nothing to serve."""
    if profile == REACT_PROFILE:
        if not (project / "index.html").is_file():
            raise PreviewError("NO_WEB_APP")
        # Same dependency linking and build as the profile's checks (app/projects/profiles.py).
        script = (
            "mkdir -p node_modules && ln -sfn /opt/deps/node_modules/* /opt/deps/node_modules/.bin "
            "node_modules/ && vite build --outDir /tmp/dist --emptyOutDir --logLevel error && "
            f"exec python -m http.server {APP_PORT} --bind 0.0.0.0 --directory /tmp/dist"
        )
        return REACT_IMAGE, (), ("sh", "-c", script)
    module = find_app_module(project)
    if module is None:
        raise PreviewError("NO_WEB_APP")
    return (
        PREVIEW_IMAGE,
        ("--env", "PYTHONPATH=src"),
        ("python", "-m", "uvicorn", f"{module}:app", "--host", "0.0.0.0", "--port", str(APP_PORT)),  # noqa: S104 (internal network)
    )


def _wait_until_serving(port: int, timeout: float) -> bool:
    """True once the app answers an HTTP request through the gateway (any status)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3):  # noqa: S310
                return True
        except urllib.error.HTTPError:
            return True  # the app answered, even if with an error page
        except (OSError, urllib.error.URLError):
            time.sleep(0.5)
    return False


class PreviewRunner:
    def __init__(self, sandbox: DockerSandbox | None = None, temp_root: Path | None = None) -> None:
        self.sandbox = sandbox or DockerSandbox()
        self.temp_root = temp_root

    def _docker(self, *args: str) -> subprocess.CompletedProcess[str]:
        return self.sandbox._quick(*args)  # noqa: SLF001 (the sandbox's own Docker call)

    def start(self, preview_id: uuid.UUID, project: Path, profile: str = WEB_PROFILE) -> int:
        """Starts the preview and returns its port on 127.0.0.1. Raises PreviewError (and
        cleans up) when it cannot; SandboxUnavailableError when Docker or the image is missing."""
        image, options, command = app_command(profile, project)
        self.sandbox.ensure_image(PREVIEW_IMAGE)
        if image != PREVIEW_IMAGE:
            self.sandbox.ensure_image(image)
        names = names_for(preview_id, self.temp_root)
        limits: SandboxLimits = self.sandbox.limits
        try:
            work = names.folder / "work"
            work.mkdir(parents=True, exist_ok=False)
            copy_tree(project, work)
            for path in [work, *work.rglob("*")]:
                path.chmod(0o777 if path.is_dir() else 0o666)
            hardening = [
                "--read-only",
                "--tmpfs", f"/tmp:rw,nosuid,nodev,size={limits.tmpfs_mb}m",  # noqa: S108
                "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges",
                "--user", container_user(),
                "--env", "HOME=/tmp",
                "--pull", "never",
            ]  # fmt: skip
            steps: list[tuple[str, ...]] = [
                ("network", "create", "--internal", names.network),
                (
                    "run", "--detach", "--name", names.app,
                    "--network", names.network, "--network-alias", "app",
                    *hardening,
                    "--pids-limit", str(limits.pids),
                    "--memory", f"{limits.memory_mb}m",
                    "--memory-swap", f"{limits.memory_mb}m",
                    "--cpus", str(limits.cpus),
                    *options,
                    "--volume", f"{work.resolve()}:/work:rw",
                    "--workdir", "/work",
                    image,
                    *command,
                ),
                (
                    "run", "--detach", "--name", names.gateway,
                    "--network", "bridge",
                    "--publish", f"127.0.0.1::{GATEWAY_PORT}",
                    *hardening,
                    "--pids-limit", "64",
                    "--memory", "128m",
                    "--memory-swap", "128m",
                    "--cpus", "0.5",
                    PREVIEW_IMAGE,
                    "python", "-c", FORWARDER,
                ),
                ("network", "connect", names.network, names.gateway),
            ]  # fmt: skip
            for step in steps:
                if self._docker(*step).returncode != 0:
                    raise PreviewError("PREVIEW_START_FAILED")
            mapped = self._docker("port", names.gateway, f"{GATEWAY_PORT}/tcp")
            port = _parse_port(mapped.stdout) if mapped.returncode == 0 else None
            if port is None:
                raise PreviewError("PREVIEW_START_FAILED")
            if not _wait_until_serving(port, READY_TIMEOUT_SECONDS):
                raise PreviewError("APP_DID_NOT_START")
            return port
        except BaseException:
            self.stop(preview_id)
            raise

    def stop(self, preview_id: uuid.UUID) -> None:
        """Removes the preview's containers, network and copy. Idempotent, best effort."""
        names = names_for(preview_id, self.temp_root)
        for args in (
            ("rm", "--force", names.gateway, names.app),
            ("network", "rm", names.network),
        ):
            try:
                self._docker(*args)
            except SandboxUnavailableError:
                break
        if names.folder.exists() and not names.folder.is_symlink():
            shutil.rmtree(names.folder, ignore_errors=True)


def _parse_port(text: str) -> int | None:
    """The host port from `docker port` output (`127.0.0.1:49153`)."""
    for line in text.splitlines():
        host, _, port = line.strip().rpartition(":")
        if host == "127.0.0.1" and port.isdigit():
            return int(port)
    return None
