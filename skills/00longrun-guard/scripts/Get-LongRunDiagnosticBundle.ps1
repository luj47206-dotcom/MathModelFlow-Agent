param(
    [string]$TaskId,
    [string]$TaskDirectory,
    [string]$TaskRoot,
    [ValidateRange(10,1000)][int]$TailLines = 200
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

if (-not $TaskDirectory) {
    if (-not $TaskId) { throw 'TaskId or TaskDirectory is required.' }
    $TaskDirectory = Join-Path (Get-LongRunRoot -TaskRoot $TaskRoot) $TaskId
}
$TaskDirectory = [System.IO.Path]::GetFullPath($TaskDirectory)
$manifest = Read-JsonFile -Path (Join-Path $TaskDirectory 'manifest.json')
$state = Read-JsonFile -Path (Join-Path $TaskDirectory 'state.json')

function Get-TailSafe([string]$Path, [int]$Count) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return @() }
    return @(Get-Content -LiteralPath $Path -Tail $Count -Encoding UTF8 -ErrorAction SilentlyContinue)
}

function Get-FileEvidence([string]$Path) {
    if (-not $Path) { return [pscustomobject]@{ path = $null; exists = $false; bytes = 0; json_valid = $null; last_write_utc = $null } }
    $resolved = if ([System.IO.Path]::IsPathRooted($Path)) { [System.IO.Path]::GetFullPath($Path) } else { [System.IO.Path]::GetFullPath((Join-Path ([string]$manifest.working_directory) $Path)) }
    if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) { return [pscustomobject]@{ path = $resolved; exists = $false; bytes = 0; json_valid = $null; last_write_utc = $null } }
    $file = Get-Item -LiteralPath $resolved
    $jsonValid = $null
    if ($file.Extension -ieq '.json') {
        try { Get-Content -LiteralPath $resolved -Raw -Encoding UTF8 | ConvertFrom-Json | Out-Null; $jsonValid = $true } catch { $jsonValid = $false }
    }
    return [pscustomobject]@{ path = $resolved; exists = $true; bytes = $file.Length; json_valid = $jsonValid; last_write_utc = $file.LastWriteTimeUtc.ToString('o') }
}

$policy = Get-OptionalProperty -Object $manifest -Name 'recovery_policy'
$checkpoint = if ($null -ne $policy) { Get-FileEvidence -Path ([string](Get-OptionalProperty -Object $policy -Name 'checkpoint_path')) } else { Get-FileEvidence -Path $null }
$heartbeatPath = Join-Path $TaskDirectory 'app_heartbeat.json'
$heartbeat = if (Test-Path -LiteralPath $heartbeatPath) { try { Read-JsonFile -Path $heartbeatPath } catch { [pscustomobject]@{ unreadable = $true; error = $_.Exception.Message } } } else { $null }
$requestPath = Join-Path $TaskDirectory 'diagnosis_request.json'
$reportPath = Join-Path $TaskDirectory 'diagnosis_report.json'
$driveRoot = [System.IO.Path]::GetPathRoot([string]$manifest.working_directory)
$drive = Get-PSDrive -Name $driveRoot.TrimEnd(':','\') -ErrorAction SilentlyContinue

[pscustomobject]@{
    schema_version = 1
    task_id = [string]$manifest.task_id
    collected_at_utc = Get-UtcTimestamp
    readonly = $true
    manifest_schema_version = [int]$manifest.schema_version
    task_name = [string]$manifest.name
    working_directory = [string]$manifest.working_directory
    working_directory_exists = Test-Path -LiteralPath ([string]$manifest.working_directory) -PathType Container
    state = $state
    worker_identity_healthy = Test-ProcessIdentity -Identity (Get-OptionalProperty -Object $state -Name 'worker_identity')
    target_identity_healthy = Test-ProcessIdentity -Identity (Get-OptionalProperty -Object $state -Name 'target_identity')
    heartbeat = $heartbeat
    checkpoint = $checkpoint
    recovery_policy = $policy
    diagnosis_request = if (Test-Path -LiteralPath $requestPath) { Read-JsonFile -Path $requestPath } else { $null }
    existing_diagnosis_report = if (Test-Path -LiteralPath $reportPath) { Read-JsonFile -Path $reportPath } else { $null }
    stdout_tail = Get-TailSafe -Path (Join-Path $TaskDirectory 'stdout.log') -Count $TailLines
    stderr_tail = Get-TailSafe -Path (Join-Path $TaskDirectory 'stderr.log') -Count $TailLines
    disk = if ($null -ne $drive) { [pscustomobject]@{ root = $driveRoot; free_bytes = [long]$drive.Free; used_bytes = [long]$drive.Used } } else { $null }
}
