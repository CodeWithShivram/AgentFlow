# Live smoke test (Step 9.26, ADR-0071): builds one real project through the running stack and
# prints outcome, time, first-gate result, fix rounds, flows and token use.
# Usage (from the repo root, with the stack running: scripts/dev.ps1 up):
#   powershell -ExecutionPolicy Bypass -File scripts/live-smoke.ps1 [-Prompt "..."] [-ApiPort 8010]
# With a real model provider configured in .env, this makes real (paid) model calls.
param([string]$Prompt = '', [int]$ApiPort = 8010)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
try {
    Invoke-WebRequest -UseBasicParsing "http://localhost:$ApiPort/api/v1/health/ready" -TimeoutSec 10 | Out-Null
} catch {
    throw "The API on port $ApiPort is not ready. Start the stack: scripts/dev.ps1 up"
}
$arguments = @('run', 'python', (Join-Path $root 'scripts/live_smoke.py'), '--api', "http://localhost:$ApiPort/api/v1")
if ($Prompt) { $arguments += @('--prompt', $Prompt) }
Push-Location (Join-Path $root 'backend')
try {
    & uv @arguments
    exit $LASTEXITCODE
} finally { Pop-Location }
