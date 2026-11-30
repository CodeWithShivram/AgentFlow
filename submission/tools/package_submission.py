"""Builds dist/Project_Source_Code.zip and dist/Complete_Project_Submission.zip, then scans both.

Run from the repository root:  python submission/tools/package_submission.py

- Source files come from Git (`git ls-files --cached --others --exclude-standard`), so ignored
  files (.env, .venv, node_modules, caches, test output) can never be included. dist/ and
  submission/ are left out of the source archive.
- A denylist and a secret scan run over every archived file; any hit fails the build.
"""

import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SUB = ROOT / "submission"
DENY = re.compile(
    r"(^|/)(\.env|\.env\.local|\.env\.production)$|(^|/)(node_modules|\.venv|__pycache__|\.next|"
    r"\.pytest_cache|\.mypy_cache|\.ruff_cache|test-results|playwright-report)(/|$)|"
    r"\.(pem|key|p12|pfx|sqlite3?|db|log)$|(^|/)id_(rsa|ed25519)$"
)
SECRETS = [
    ("private key", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS key", re.compile(rb"AKIA[0-9A-Z]{16}")),
    ("Google API key", re.compile(rb"AIza[0-9A-Za-z_\-]{35}")),
    ("Google OAuth token", re.compile(rb"AQ\.Ab8[0-9A-Za-z_\-]{20,}")),
    ("OpenAI key", re.compile(rb"sk-(proj-)?[A-Za-z0-9]{32,}")),
    ("Anthropic key", re.compile(rb"sk-ant-[A-Za-z0-9_\-]{30,}")),
    ("GitHub token", re.compile(rb"gh[pousr]_[A-Za-z0-9]{36}")),
    ("credential URL", re.compile(rb"postgres(ql)?://[^:\s/]+:[^@\s]{8,}@")),
]
# Known fake values used by AgentFlow's own tests of its secret scanner and log redaction
# (sequential letters/digits, never real credentials). Matching is by value, not by file, so a
# real secret added to a test file would still be caught.
KNOWN_FAKE = re.compile(
    rb"AKIAABCDEFGHIJKLMNOP|sk-(proj-)?abcdefghij[a-z0-9]*|sk-abc[a-z0-9]*3456|"
    rb"ghp_abcdefghijklmnopqrstuvwxyz0123456789|s3cr3tvalue|AKIAA{16}|sk-a{20,}|"
    rb"://user:password@|<password>@"
)
BASE64_BODY = re.compile(rb"[A-Za-z0-9+/=]{40,}")
ALLOWED_FIXTURE_FILES = {"submission/tools/package_submission.py"}


def git_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT, capture_output=True, check=True,
    ).stdout.decode()
    return sorted(p for p in out.split("\0") if p and (ROOT / p).is_file())


def scan(name: str, data: bytes, hits: list[str]) -> None:
    if name in ALLOWED_FIXTURE_FILES:
        return
    for label, pattern in SECRETS:
        for match in pattern.finditer(data):
            window = data[max(0, match.start() - 40): match.end() + 200]
            if KNOWN_FAKE.search(window):
                continue
            if label == "private key" and not BASE64_BODY.search(data[match.end(): match.end() + 400]):
                continue  # a header without a key body (test fixture), not a key
            hits.append(f"{name}: {label}")
            break


def build_source() -> tuple[int, list[str]]:
    files = [p for p in git_files() if not p.startswith(("dist/", "submission/")) and not DENY.search(p)]
    hits: list[str] = []
    target = DIST / "Project_Source_Code.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in files:
            data = (ROOT / rel).read_bytes()
            scan(rel, data, hits)
            zf.writestr(f"AgentFlow/{rel}", data)
    return len(files), hits


def build_complete() -> tuple[int, list[str]]:
    hits: list[str] = []
    entries: list[tuple[str, Path]] = []
    entries.append(("Source_Code/Project_Source_Code.zip", DIST / "Project_Source_Code.zip"))
    documentation = {
        "01_Project_Overview": "Project_Overview", "02_Requirements": "SRS", "03_System_Architecture": "Architecture",
        "04_Technical_Design": "LLD", "05_API_Documentation": "API_Documentation", "06_Database_Design": "Database_Design",
        "07_Implementation_Guide": "Developer_Guide", "08_Testing_And_Quality": "Testing_And_Quality",
        "09_Security": "Security_Assessment", "10_Deployment_And_DevOps": "Deployment_Guide",
        "11_User_Documentation": "User_Manual", "12_Project_Management": "Project_Management",
        "13_Portfolio_Assets": "Portfolio_Assets", "14_Final_Reports": "Final_Report", "00_Project_Discovery": "Project_Discovery",
        "15_Presentation": "Presentation_Notes",
    }
    for folder, label in documentation.items():
        for path in sorted((SUB / folder).rglob("*")):
            if path.is_file() and "diagrams" not in path.relative_to(SUB / folder).parts:
                entries.append((f"Documentation/{label}/{path.relative_to(SUB / folder).as_posix()}", path))
    diagrams = SUB / "03_System_Architecture" / "diagrams"
    for path in sorted(diagrams.glob("*.mmd")):
        entries.append((f"Architecture_Diagrams/Mermaid/{path.name}", path))
    for kind in ("svg", "png"):
        for path in sorted((diagrams / kind).glob(f"*.{kind}")):
            entries.append((f"Architecture_Diagrams/{kind.upper()}/{path.name}", path))
    entries.append(("Architecture_Diagrams/README.md", diagrams / "README.md"))
    for path in sorted((DIST / "pdf").glob("*.pdf")):
        entries.append((f"Reports/{path.name}", path))
    entries.append(("Presentation/Project_Presentation.pptx", DIST / "presentation" / "Project_Presentation.pptx"))
    for name in ("PROGRESS.md", "FINAL_DELIVERY_VALIDATION.md"):
        if (SUB / name).is_file():
            entries.append((f"Documentation/{name}", SUB / name))
    for path in sorted((SUB / "tools").glob("*")):
        entries.append((f"Documentation/Tools/{path.name}", path))
    entries.append(("README.md", DIST / "SUBMISSION_README.md"))
    target = DIST / "Complete_Project_Submission.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for arc, path in entries:
            data = path.read_bytes()
            if not arc.endswith((".zip", ".pdf", ".pptx", ".png")):
                scan(f"submission:{arc}", data, hits)
            zf.writestr(f"Complete_Project_Submission/{arc}", data)
    return len(entries), hits


if __name__ == "__main__":
    count, hits = build_source()
    print(f"Project_Source_Code.zip: {count} files")
    count2, hits2 = build_complete()
    print(f"Complete_Project_Submission.zip: {count2} entries")
    for hit in hits + hits2:
        print("SECRET?", hit)
    sys.exit(1 if hits or hits2 else 0)
