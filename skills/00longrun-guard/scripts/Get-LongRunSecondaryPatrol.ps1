param(
    [string]$TaskRoot,
    [ValidateRange(1,168)][int]$RecentHours = 24
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

$root = Get-LongRunRoot -TaskRoot $TaskRoot
$cutoff = [DateTime]::UtcNow.AddHours(-$RecentHours)
$tasks = @()
if (Test-Path -LiteralPath $root) {
    foreach ($directory in Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue) {
        $manifestPath = Join-Path $directory.FullName 'manifest.json'
        $statePath = Join-Path $directory.FullName 'state.json'
        if (-not (Test-Path -LiteralPath $manifestPath) -or -not (Test-Path -LiteralPath $statePath)) { continue }
        try {
            $manifest = Read-JsonFile -Path $manifestPath
            $state = Read-JsonFile -Path $statePath
            if ([DateTime]::Parse([string]$state.updated_at_utc).ToUniversalTime() -lt $cutoff) { continue }
            $requestPath = Join-Path $directory.FullName 'diagnosis_request.json'
            $reportPath = Join-Path $directory.FullName 'diagnosis_report.json'
            $tasks += [pscustomobject]@{
                task_id = [string]$manifest.task_id
                name = [string]$manifest.name
                state = [string]$state.state
                reason = [string]$state.reason
                updated_at_utc = [string]$state.updated_at_utc
                diagnosis_status = if (Test-Path -LiteralPath $reportPath) { 'completed' } elseif (Test-Path -LiteralPath $requestPath) { 'pending' } else { 'not_requested' }
                task_directory = $directory.FullName
            }
        } catch {}
    }
}
[pscustomobject]@{
    schema_version = 1
    generated_at_utc = Get-UtcTimestamp
    readonly = $true
    role = 'hourly_summary_or_secondary_patrol'
    primary_monitor = 'Windows LongRun Guard scheduled scanner'
    total_recent = $tasks.Count
    running = @($tasks | Where-Object state -eq 'RUNNING').Count
    attention = @($tasks | Where-Object { $_.state -in @('FAILED','STALLED') }).Count
    pending_codex_diagnosis = @($tasks | Where-Object diagnosis_status -eq 'pending').Count
    tasks = @($tasks | Sort-Object updated_at_utc -Descending)
}
