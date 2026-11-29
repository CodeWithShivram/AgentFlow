# Builds the sandbox images for the stack profiles (ADR-0050). Run from the repo root:
#   powershell -ExecutionPolicy Bypass -File scripts/sandbox.ps1 build
# Images are built locally and never pulled at run time; the sandbox refuses missing images.
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('build', 'list')]
    [string]$Action
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
# Keep in sync with app/projects/profiles.py (StackProfile.image).
# Ordered: node-24-react builds on python-3.12-web (ADR-0079).
$images = [ordered]@{
    'python-3.12'        = 'agentflow-sandbox/python-3.12:1'
    'node-24-typescript' = 'agentflow-sandbox/node-24-typescript:1'
    'python-3.12-web'    = 'agentflow-sandbox/python-3.12-web:1'
    'node-24-react'      = 'agentflow-sandbox/node-24-react:1'
}
# Images that reuse another image's check scripts build from infrastructure/sandbox (ADR-0079).
$sharedContext = @('node-24-react')
switch ($Action) {
    'build' {
        foreach ($profile in $images.Keys) {
            $folder = Join-Path $root "infrastructure/sandbox/$profile"
            if ($sharedContext -contains $profile) {
                & docker build --pull=false --tag $images[$profile] --file (Join-Path $folder 'Dockerfile') (Join-Path $root 'infrastructure/sandbox')
            } else {
                & docker build --pull=false --tag $images[$profile] $folder
            }
            if ($LASTEXITCODE -ne 0) { throw "building $profile failed (exit $LASTEXITCODE)" }
        }
    }
    'list' { & docker image ls 'agentflow-sandbox/*' }
}
