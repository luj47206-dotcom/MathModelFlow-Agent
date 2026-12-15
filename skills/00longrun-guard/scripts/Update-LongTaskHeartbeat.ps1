param(
    [string]$TaskDirectory = $env:MODELFLOW_LONGRUN_TASK_DIR,
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$Phase,
    [long]$Completed = -1,
    [long]$Total = -1,
    [string]$Message = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

if (-not $TaskDirectory) { throw 'TaskDirectory is required or MODELFLOW_LONGRUN_TASK_DIR must be set.' }
$manifest = Read-JsonFile -Path (Join-Path $TaskDirectory 'manifest.json')
$path = Join-Path $TaskDirectory 'app_heartbeat.json'
$sequence = 1
if (Test-Path -LiteralPath $path) {
    try { $sequence = [int](Read-JsonFile -Path $path).sequence + 1 } catch { $sequence = 1 }
}
$heartbeat = [ordered]@{
    schema_version = 1
    task_id = [string]$manifest.task_id
    updated_at_utc = Get-UtcTimestamp
    sequence = $sequence
    phase = $Phase
    completed = $Completed
    total = $Total
    message = $Message
}
Write-JsonAtomic -Value $heartbeat -Path $path
[pscustomobject]$heartbeat
