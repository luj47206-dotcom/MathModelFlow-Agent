param(
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$Name,
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$FilePath,
    [string[]]$ArgumentList = @(),
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$WorkingDirectory,
    [ValidateSet('process','external')][string]$HeartbeatMode = 'process',
    [ValidateRange(10,86400)][int]$HeartbeatTimeoutSeconds = 900,
    [ValidateRange(2,10)][int]$SuspicionThreshold = 3,
    [switch]$EnableTransientRetry,
    [string]$ResumeFilePath,
    [string[]]$ResumeArgumentList = @(),
    [string]$CheckpointPath,
    [switch]$ConfirmResumeSafe,
    [ValidateRange(1,3600)][int]$RetryDelaySeconds = 60,
    [string]$TaskRoot,
    [switch]$DisableCodexDiagnosisRequest,
    [switch]$SuppressNotification
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

$working = [System.IO.Path]::GetFullPath($WorkingDirectory)
if (-not (Test-Path -LiteralPath $working -PathType Container)) { throw "Working directory does not exist: $working" }
if ($EnableTransientRetry) {
    if (-not $ResumeFilePath) { throw 'ResumeFilePath is required when EnableTransientRetry is set.' }
    if (-not $CheckpointPath) { throw 'CheckpointPath is required when EnableTransientRetry is set.' }
    if (-not $ConfirmResumeSafe) { throw 'ConfirmResumeSafe is required to declare the resume command idempotent or checkpoint-safe.' }
} elseif ($ResumeFilePath -or $CheckpointPath -or $ConfirmResumeSafe) {
    throw 'Recovery parameters require EnableTransientRetry.'
}

$root = Get-LongRunRoot -TaskRoot $TaskRoot
New-Item -ItemType Directory -Path $root -Force | Out-Null
$registrationLock = Enter-LongRunScanLock -TaskRoot $root -WaitSeconds 15
if ($null -eq $registrationLock) { throw 'Could not acquire the LongRun scan lock while registering the task.' }
try {
$taskId = ([DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,8))
$taskDirectory = Join-Path $root $taskId
New-Item -ItemType Directory -Path $taskDirectory -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $taskDirectory 'alerts') -Force | Out-Null
[System.IO.File]::WriteAllText((Join-Path $taskDirectory 'stdout.log'), '', (New-Object System.Text.UTF8Encoding($false)))
[System.IO.File]::WriteAllText((Join-Path $taskDirectory 'stderr.log'), '', (New-Object System.Text.UTF8Encoding($false)))

$manifest = [ordered]@{
    schema_version = 3
    task_id = $taskId
    name = $Name
    created_at_utc = Get-UtcTimestamp
    file_path = $FilePath
    argument_list = @($ArgumentList)
    working_directory = $working
    heartbeat_mode = $HeartbeatMode
    heartbeat_timeout_seconds = $HeartbeatTimeoutSeconds
    suspicion_threshold = $SuspicionThreshold
    suppress_notification = [bool]$SuppressNotification
    recovery_policy = [ordered]@{
        enabled = [bool]$EnableTransientRetry
        max_retries = if ($EnableTransientRetry) { 1 } else { 0 }
        retry_delay_seconds = $RetryDelaySeconds
        resume_file_path = $ResumeFilePath
        resume_argument_list = @($ResumeArgumentList)
        checkpoint_path = $CheckpointPath
        resume_safe_confirmed = [bool]$ConfirmResumeSafe
    }
    diagnosis_policy = [ordered]@{
        enabled = -not [bool]$DisableCodexDiagnosisRequest
        mode = 'codex_readonly_secondary'
        primary_monitor = 'windows_guard'
        automatic_recovery_from_diagnosis = $false
    }
}
Write-JsonAtomic -Value $manifest -Path (Join-Path $taskDirectory 'manifest.json')
Set-LongRunState -TaskDirectory $taskDirectory -NewState 'CREATED' -Reason 'task registered' -Extra @{
    suspicion_count = 0
    attempt = 0
    max_attempts = if ($EnableTransientRetry) { 2 } else { 1 }
} | Out-Null

Set-LongRunGuardScheduleEnabled -TaskRoot $root -Enabled $true | Out-Null

$workerScript = Join-Path $PSScriptRoot 'Invoke-LongTaskWorker.ps1'
$worker = try {
    Start-Process -FilePath 'powershell.exe' -ArgumentList @(
        '-NoProfile','-ExecutionPolicy','Bypass','-File',$workerScript,'-TaskDirectory',$taskDirectory
    ) -WindowStyle Hidden -PassThru
} catch {
    Set-LongRunState -TaskDirectory $taskDirectory -NewState 'FAILED' -Reason ('guard worker launch failed: ' + $_.Exception.Message) | Out-Null
    throw
}
} finally {
    $registrationLock.Dispose()
}

$deadline = (Get-Date).AddSeconds(15)
do {
    Start-Sleep -Milliseconds 200
    $state = Read-JsonFile -Path (Join-Path $taskDirectory 'state.json')
    if ($state.state -in @('RUNNING','RETRY_WAIT','SUCCEEDED','FAILED')) { break }
} while ((Get-Date) -lt $deadline -and -not $worker.HasExited)

[pscustomobject]@{
    task_id = $taskId
    name = $Name
    state = [string]$state.state
    task_directory = $taskDirectory
    worker_pid = $worker.Id
}
