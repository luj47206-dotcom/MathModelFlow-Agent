param(
    [string]$TaskId,
    [string]$TaskRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

$root = Get-LongRunRoot -TaskRoot $TaskRoot
if (-not (Test-Path -LiteralPath $root)) { return }
$directories = if ($TaskId) {
    @(Get-Item -LiteralPath (Join-Path $root $TaskId) -ErrorAction Stop)
} else {
    @(Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)
}

foreach ($directory in $directories) {
    $manifestPath = Join-Path $directory.FullName 'manifest.json'
    $statePath = Join-Path $directory.FullName 'state.json'
    if (-not (Test-Path -LiteralPath $manifestPath) -or -not (Test-Path -LiteralPath $statePath)) { continue }
    $manifest = Read-JsonFile -Path $manifestPath
    $state = Read-JsonFile -Path $statePath
    $exitCode = Get-OptionalProperty -Object $state -Name 'exit_code'
    $requestPath = Join-Path $directory.FullName 'diagnosis_request.json'
    $reportPath = Join-Path $directory.FullName 'diagnosis_report.json'
    $report = if (Test-Path -LiteralPath $reportPath) { Read-JsonFile -Path $reportPath } else { $null }
    [pscustomobject]@{
        task_id = [string]$manifest.task_id
        name = [string]$manifest.name
        state = [string]$state.state
        reason = [string]$state.reason
        updated_at_utc = [string]$state.updated_at_utc
        exit_code = $exitCode
        diagnosis_status = if ($null -ne $report) { 'completed' } elseif (Test-Path -LiteralPath $requestPath) { 'pending' } else { 'not_requested' }
        diagnosis_recommendation = if ($null -ne $report) { [string]$report.recommendation } else { $null }
        task_directory = $directory.FullName
    }
}
