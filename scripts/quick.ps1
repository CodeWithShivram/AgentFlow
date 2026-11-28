# Fast checks on what changed since HEAD (Step 9.19, ADR-0065): run before the full gate.
# Usage (from the repo root):
#   powershell -ExecutionPolicy Bypass -File scripts/quick.ps1 [-Tests]
#
# Backend: ruff format and ruff check on the changed Python files, then mypy (incremental, whole
# project). Frontend: eslint on the changed TypeScript files, the typecheck, and the Vitest tests
# related to them. -Tests also runs the backend unit tests (about 40 s; the database and sandbox
# integration tests are what make the full gate take about 10 minutes).
# The full gate (scripts/check.ps1, every test) still runs before each commit.
param([switch]$Tests)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Host "==> $Name" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit $LASTEXITCODE)" }
}

Push-Location $root
try {
    $changed = @(git diff --name-only HEAD) + @(git ls-files --others --exclude-standard)
    $changed = $changed | Where-Object { $_ -and (Test-Path $_) } | Sort-Object -Unique
} finally { Pop-Location }

$python = @($changed | Where-Object { $_ -like 'backend/*.py' } | ForEach-Object { $_.Substring('backend/'.Length) })
$typescript = @($changed | Where-Object { $_ -match '^frontend/.*\.(ts|tsx)$' } | ForEach-Object { $_.Substring('frontend/'.Length) })
Write-Host "Changed: $($python.Count) backend Python file(s), $($typescript.Count) frontend TypeScript file(s)"

if ($python.Count -gt 0 -or $Tests) {
    Push-Location (Join-Path $root 'backend')
    try {
        if ($python.Count -gt 0) {
            Invoke-Step 'backend: ruff format --check (changed)' { uv run ruff format --check @python }
            Invoke-Step 'backend: ruff check (changed)' { uv run ruff check @python }
            Invoke-Step 'backend: mypy' { uv run mypy app tests alembic }
        }
        if ($Tests) { Invoke-Step 'backend: unit tests' { uv run pytest tests/unit -x -q } }
    } finally { Pop-Location }
}

if ($typescript.Count -gt 0) {
    Push-Location (Join-Path $root 'frontend')
    try {
        Invoke-Step 'frontend: eslint (changed)' { npx eslint --max-warnings=0 @typescript }
        Invoke-Step 'frontend: typecheck' { npm run typecheck }
        Invoke-Step 'frontend: related tests' { npx vitest related --run @typescript }
    } finally { Pop-Location }
}

Write-Host 'Quick checks passed. Run scripts/check.ps1 before committing.' -ForegroundColor Green
