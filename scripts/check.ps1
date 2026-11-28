# Runs every configured quality gate for backend and frontend.
# Usage (from repo root): powershell -ExecutionPolicy Bypass -File scripts/check.ps1 [-E2E] [-NoSandbox]
# -E2E also runs the Playwright journeys against a real backend (needs infra.ps1 up; ~6 min).
# -NoSandbox skips the tests that run Docker sandbox containers (pytest -m "not sandbox"), for a
# machine without Docker. It is not faster; the gate before a commit runs everything (ADR-0065).
param([switch]$E2E, [switch]$NoSandbox)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Host "==> $Name" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit $LASTEXITCODE)" }
}

Push-Location (Join-Path $root 'backend')
try {
    Invoke-Step 'backend: ruff format --check' { uv run ruff format --check . }
    Invoke-Step 'backend: ruff check' { uv run ruff check . }
    Invoke-Step 'backend: mypy' { uv run mypy app tests alembic }
    Invoke-Step 'backend: alembic check (models match migrations)' { uv run alembic check }
    # Four parallel workers (pytest-xdist): each has its own test database, roles and Redis db (ADR-0076).
    if ($NoSandbox) { Invoke-Step 'backend: pytest (no sandbox tests)' { uv run pytest -n 4 -m 'not sandbox' } }
    else { Invoke-Step 'backend: pytest (4 workers)' { uv run pytest -n 4 } }
}
finally { Pop-Location }

Push-Location (Join-Path $root 'frontend')
try {
    Invoke-Step 'frontend: lint' { npm run lint }
    Invoke-Step 'frontend: typecheck' { npm run typecheck }
    Invoke-Step 'frontend: test' { npm test }
    # E2E builds with the E2E API URL, so it runs before the final build.
    if ($E2E) { Invoke-Step 'frontend: e2e (Playwright)' { npm run test:e2e } }
    Invoke-Step 'frontend: build' { npm run build }
}
finally { Pop-Location }

Write-Host 'All checks passed.' -ForegroundColor Green
