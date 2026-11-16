#Requires -Version 5.1
<#
.SYNOPSIS
  Runs lint, format check, type check, import contracts and tests through uv.
.PARAMETER Integration
  Also run integration tests (requires: .\scripts\db.ps1 up).
#>
[CmdletBinding()]
param([switch]$Integration)

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv was not found. Install it first: https://docs.astral.sh/uv/getting-started/installation/"
}

function Invoke-Step {
    param([string]$Name, [scriptblock]$Command)
    Write-Host "== $Name" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit code $LASTEXITCODE)." }
}

# --locked fails if uv.lock is out of date with pyproject.toml.
Invoke-Step "ruff check" { & uv run --locked ruff check . }
Invoke-Step "ruff format --check" { & uv run --locked ruff format --check . }
Invoke-Step "mypy" { & uv run --locked mypy }
Invoke-Step "import-linter" { & uv run --locked lint-imports }
Invoke-Step "pytest (unit + architecture)" { & uv run --locked pytest }
if ($Integration) {
    Invoke-Step "pytest (integration)" { & uv run --locked pytest -m integration }
}

Write-Host "All checks passed." -ForegroundColor Green
