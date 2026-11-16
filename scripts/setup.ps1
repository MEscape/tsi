#Requires -Version 5.1
<#
.SYNOPSIS
  Installs TSI with its default dependency groups using uv and creates .env.
.NOTES
  uv manages the Python version, the virtual environment (.venv) and uv.lock.
  Install uv once: https://docs.astral.sh/uv/getting-started/installation/
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv was not found. Install it first: https://docs.astral.sh/uv/getting-started/installation/"
}

& uv sync
if ($LASTEXITCODE -ne 0) { throw "uv sync failed (exit code $LASTEXITCODE)." }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
}

Write-Host "Setup complete. Next: .\scripts\db.ps1 up ; .\scripts\check.ps1"
