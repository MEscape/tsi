#Requires -Version 5.1
<#
.SYNOPSIS
  Manages the local PostgreSQL container.
.PARAMETER Action
  up | down | reset | logs
#>
[CmdletBinding()]
param([Parameter(Mandatory = $true)][ValidateSet("up", "down", "reset", "logs")][string]$Action)

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Compose {
    docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $($args -join ' ') failed (exit code $LASTEXITCODE)." }
}

switch ($Action) {
    "up"    { Invoke-Compose up -d --wait }
    "down"  { Invoke-Compose down }
    "reset" { Invoke-Compose down -v; Invoke-Compose up -d --wait }
    "logs"  { Invoke-Compose logs -f postgres }
}
