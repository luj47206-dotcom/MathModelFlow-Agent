param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

$testRoot = Join-Path $env:TEMP ('ModelFlow-LongRunGuard-Test-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testRoot -Force | Out-Null
$failures = New-Object System.Collections.Generic.List[string]

function Assert-Equal($Actual, $Expected, [string]$Name) {
    if ([string]$Actual -ne [string]$Expected) { $failures.Add("$Name expected '$Expected' but got '$Actual'") }
}

function Assert-True($Actual, [string]$Name) {
    if (-not [bool]$Actual) { $failures.Add("$Name expected true but got '$Actual'") }
}

function Wait-State([string]$TaskDirectory, [string[]]$States, [int]$Seconds = 20) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        $state = Read-JsonFile -Path (Join-Path $TaskDirectory 'state.json')
        if ([string]$state.state -in $States) { return $state }
        Start-Sleep -Milliseconds 200
    } while ((Get-Date) -lt $deadline)
    return $state
}

function Wait-File([string]$Path, [int]$Seconds = 5) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        if (Test-Path -LiteralPath $Path -PathType Leaf) { return $true }
        Start-Sleep -Milliseconds 100
    } while ((Get-Date) -lt $deadline)
    return $false
}

try {
    $normal = & (Join-Path $PSScriptRoot 'Start-LongTask.ps1') -Name 'test-success' -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-Command','Write-Output ok; exit 0') -WorkingDirectory $testRoot -TaskRoot $testRoot -SuppressNotification
    $normalState = Wait-State -TaskDirectory $normal.task_directory -States @('SUCCEEDED','FAILED')
    Assert-Equal $normalState.state 'SUCCEEDED' 'normal exit state'
    Assert-Equal $normalState.exit_code 0 'normal exit code'

    $failure = & (Join-Path $PSScriptRoot 'Start-LongTask.ps1') -Name 'test-failure' -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-Command','Write-Error boom; exit 7') -WorkingDirectory $testRoot -TaskRoot $testRoot -SuppressNotification
    $failureState = Wait-State -TaskDirectory $failure.task_directory -States @('SUCCEEDED','FAILED')
    Assert-Equal $failureState.state 'FAILED' 'nonzero exit state'
    Assert-Equal $failureState.exit_code 7 'nonzero exit code'
    Assert-True (Wait-File -Path (Join-Path $failure.task_directory 'diagnosis_request.json')) 'unknown failure diagnosis request'

    $stateHashBefore = (Get-FileHash -LiteralPath (Join-Path $failure.task_directory 'state.json') -Algorithm SHA256).Hash
    $bundle = & (Join-Path $PSScriptRoot 'Get-LongRunDiagnosticBundle.ps1') -TaskDirectory $failure.task_directory
    $stateHashAfter = (Get-FileHash -LiteralPath (Join-Path $failure.task_directory 'state.json') -Algorithm SHA256).Hash
    Assert-Equal $bundle.readonly $true 'diagnostic bundle readonly marker'
    Assert-Equal $stateHashAfter $stateHashBefore 'diagnostic bundle state immutability'

    $resumeGateRejected = $false
    try {
        & (Join-Path $PSScriptRoot 'Write-LongRunDiagnosisReport.ps1') -TaskDirectory $failure.task_directory `
            -FindingClass inconclusive -Recommendation resume_recommended -Confidence low `
            -Summary 'test' -Rationale 'test' -ErrorAction Stop | Out-Null
    } catch { $resumeGateRejected = $true }
    Assert-True $resumeGateRejected 'diagnosis resume recommendation gate'

    $manualReport = & (Join-Path $PSScriptRoot 'Write-LongRunDiagnosisReport.ps1') -TaskDirectory $failure.task_directory `
        -FindingClass inconclusive -Recommendation manual_intervention_required -Confidence low `
        -Summary 'unknown test failure' -Rationale 'no transient evidence' -Evidence @('exit code 7')
    Assert-Equal $manualReport.recovery_authorized $false 'diagnosis report no authorization'
    Assert-Equal $manualReport.workflow_state_changed $false 'diagnosis report state immutability marker'

    $patrol = & (Join-Path $PSScriptRoot 'Get-LongRunSecondaryPatrol.ps1') -TaskRoot $testRoot
    Assert-Equal $patrol.readonly $true 'secondary patrol readonly marker'
    Assert-True ($patrol.total_recent -ge 1) 'secondary patrol task discovery'

    $recoveryScript = Join-Path $testRoot 'recovery-fixture.ps1'
    $fixture = @'
param([string]$Marker, [string]$Checkpoint, [string]$Mode)
if ($Mode -eq 'transient' -and (Test-Path -LiteralPath $Marker)) {
    Write-Output 'resumed successfully'
    exit 0
}
if ($Mode -eq 'corrupt') {
    [System.IO.File]::WriteAllText($Checkpoint, 'not-json')
    [Console]::Error.WriteLine('HTTP 503 Service Unavailable')
    exit 9
}
[System.IO.File]::WriteAllText($Checkpoint, '{"valid":true}')
if ($Mode -eq 'nontransient') {
    [Console]::Error.WriteLine('ValueError: invalid model input')
    exit 8
}
[System.IO.File]::WriteAllText($Marker, 'ready')
[Console]::Error.WriteLine('HTTP 503 Service Unavailable')
exit 9
'@
    [System.IO.File]::WriteAllText($recoveryScript, $fixture, (New-Object System.Text.UTF8Encoding($false)))

    $transientMarker = Join-Path $testRoot 'transient.marker'
    $transientCheckpoint = Join-Path $testRoot 'transient.json'
    $transientArgs = @('-NoProfile','-File',$recoveryScript,$transientMarker,$transientCheckpoint,'transient')
    $transient = & (Join-Path $PSScriptRoot 'Start-LongTask.ps1') -Name 'test-transient-recovery' -FilePath 'powershell.exe' -ArgumentList $transientArgs -WorkingDirectory $testRoot -TaskRoot $testRoot -EnableTransientRetry -ResumeFilePath 'powershell.exe' -ResumeArgumentList $transientArgs -CheckpointPath $transientCheckpoint -ConfirmResumeSafe -RetryDelaySeconds 1 -SuppressNotification
    $transientState = Wait-State -TaskDirectory $transient.task_directory -States @('SUCCEEDED','FAILED')
    Assert-Equal $transientState.state 'SUCCEEDED' 'transient recovery state'
    Assert-Equal $transientState.attempt 2 'transient recovery attempt'
    Assert-Equal $transientState.recovery_performed $true 'transient recovery performed'
    Assert-Equal $transientState.last_error_class 'service_unavailable' 'transient error class'

    $nontransientCheckpoint = Join-Path $testRoot 'nontransient.json'
    $nontransientArgs = @('-NoProfile','-File',$recoveryScript,(Join-Path $testRoot 'nontransient.marker'),$nontransientCheckpoint,'nontransient')
    $nontransient = & (Join-Path $PSScriptRoot 'Start-LongTask.ps1') -Name 'test-nontransient-denied' -FilePath 'powershell.exe' -ArgumentList $nontransientArgs -WorkingDirectory $testRoot -TaskRoot $testRoot -EnableTransientRetry -ResumeFilePath 'powershell.exe' -ResumeArgumentList $nontransientArgs -CheckpointPath $nontransientCheckpoint -ConfirmResumeSafe -RetryDelaySeconds 1 -SuppressNotification
    $nontransientState = Wait-State -TaskDirectory $nontransient.task_directory -States @('SUCCEEDED','FAILED')
    Assert-Equal $nontransientState.state 'FAILED' 'nontransient state'
    Assert-Equal $nontransientState.attempt 1 'nontransient attempt limit'
    Assert-Equal $nontransientState.recovery_performed $false 'nontransient recovery denied'
    Assert-True (Wait-File -Path (Join-Path $nontransient.task_directory 'diagnosis_request.json')) 'nontransient diagnosis request'

    $corruptCheckpoint = Join-Path $testRoot 'corrupt.json'
    $corruptArgs = @('-NoProfile','-File',$recoveryScript,(Join-Path $testRoot 'corrupt.marker'),$corruptCheckpoint,'corrupt')
    $corrupt = & (Join-Path $PSScriptRoot 'Start-LongTask.ps1') -Name 'test-corrupt-checkpoint' -FilePath 'powershell.exe' -ArgumentList $corruptArgs -WorkingDirectory $testRoot -TaskRoot $testRoot -EnableTransientRetry -ResumeFilePath 'powershell.exe' -ResumeArgumentList $corruptArgs -CheckpointPath $corruptCheckpoint -ConfirmResumeSafe -RetryDelaySeconds 1 -SuppressNotification
    $corruptState = Wait-State -TaskDirectory $corrupt.task_directory -States @('SUCCEEDED','FAILED')
    Assert-Equal $corruptState.state 'FAILED' 'corrupt checkpoint state'
    Assert-Equal $corruptState.attempt 1 'corrupt checkpoint attempt limit'
    Assert-Equal $corruptState.recovery_performed $false 'corrupt checkpoint recovery denied'

    $retryWaitDirectory = Join-Path $testRoot 'retry-wait-scan-fixture'
    New-Item -ItemType Directory -Path $retryWaitDirectory -Force | Out-Null
    Write-JsonAtomic -Path (Join-Path $retryWaitDirectory 'manifest.json') -Value ([ordered]@{
        schema_version = 2
        task_id = 'retry-wait-scan-fixture'
        name = 'retry-wait-scan-fixture'
        heartbeat_mode = 'process'
        suppress_notification = $true
    })
    Set-LongRunState -TaskDirectory $retryWaitDirectory -NewState 'RETRY_WAIT' -Reason 'test fixture' -Extra @{
        worker_identity = Get-ProcessIdentity -ProcessId $PID
        target_identity = [ordered]@{ pid = 999999; start_time_utc = '2000-01-01T00:00:00Z'; process_name = 'absent' }
        suspicion_count = 0
    } | Out-Null
    & (Join-Path $PSScriptRoot 'Scan-LongTasks.ps1') -TaskRoot $testRoot -NoNotification | Out-Null
    $retryWaitState = Read-JsonFile -Path (Join-Path $retryWaitDirectory 'state.json')
    Assert-Equal $retryWaitState.state 'RETRY_WAIT' 'retry wait scanner preservation'
    Set-LongRunState -TaskDirectory $retryWaitDirectory -NewState 'CANCELLED' -Reason 'test fixture cleanup' -Extra @{
        worker_identity = $null
        target_identity = $null
    } | Out-Null

    $stalled = & (Join-Path $PSScriptRoot 'Start-LongTask.ps1') -Name 'test-stalled' -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-Command','Start-Sleep -Seconds 30') -WorkingDirectory $testRoot -TaskRoot $testRoot -HeartbeatMode external -HeartbeatTimeoutSeconds 10 -SuspicionThreshold 2 -SuppressNotification
    $manifestPath = Join-Path $stalled.task_directory 'manifest.json'
    $manifest = Read-JsonFile -Path $manifestPath
    $manifest.heartbeat_timeout_seconds = 0
    Write-JsonAtomic -Value $manifest -Path $manifestPath
    & (Join-Path $PSScriptRoot 'Scan-LongTasks.ps1') -TaskRoot $testRoot -NoNotification | Out-Null
    & (Join-Path $PSScriptRoot 'Scan-LongTasks.ps1') -TaskRoot $testRoot -NoNotification | Out-Null
    $stalledState = Read-JsonFile -Path (Join-Path $stalled.task_directory 'state.json')
    Assert-Equal $stalledState.state 'STALLED' 'stalled heartbeat state'

    if ($null -ne $stalledState.target_identity -and (Test-ProcessIdentity -Identity $stalledState.target_identity)) {
        Stop-Process -Id ([int]$stalledState.target_identity.pid) -Force -ErrorAction SilentlyContinue
    }
    if ($null -ne $stalledState.worker_identity -and (Test-ProcessIdentity -Identity $stalledState.worker_identity)) {
        Stop-Process -Id ([int]$stalledState.worker_identity.pid) -Force -ErrorAction SilentlyContinue
    }

    $lockPath = Join-Path $testRoot 'scan.lock'
    $held = New-Object System.IO.FileStream($lockPath, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
    try {
        $locked = & (Join-Path $PSScriptRoot 'Scan-LongTasks.ps1') -TaskRoot $testRoot -NoNotification -PassThru
        Assert-Equal $locked.result 'SKIPPED_LOCKED' 'single instance lock'
    } finally { $held.Dispose() }

    Assert-Equal (Get-LongRunActiveTaskCount -TaskRoot $testRoot) 0 'idle active task count'
    Write-JsonAtomic -Path (Join-Path $testRoot 'guard_schedule.json') -Value ([ordered]@{
        schema_version = 1
        task_name = 'test-guard-schedule'
        task_root = $testRoot
    })
    $binding = Get-LongRunScheduleBinding -TaskRoot $testRoot
    Assert-Equal $binding.task_name 'test-guard-schedule' 'schedule binding root match'

    if ($failures.Count -gt 0) { throw ($failures -join [Environment]::NewLine) }
    [pscustomobject]@{
        result = 'LONGRUN_GUARD_TEST_PASS'
        tests = 15
        temporary_artifacts_cleaned = $true
    }
} finally {
    Get-ChildItem -LiteralPath $testRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $statePath = Join-Path $_.FullName 'state.json'
        if (Test-Path -LiteralPath $statePath) {
            try {
                $state = Read-JsonFile -Path $statePath
                foreach ($identity in @($state.target_identity, $state.worker_identity)) {
                    if ($null -ne $identity -and (Test-ProcessIdentity -Identity $identity)) {
                        Stop-Process -Id ([int]$identity.pid) -Force -ErrorAction SilentlyContinue
                    }
                }
            } catch {}
        }
    }
    $resolvedTestRoot = [System.IO.Path]::GetFullPath($testRoot)
    $resolvedTempRoot = [System.IO.Path]::GetFullPath($env:TEMP).TrimEnd('\') + '\'
    if ($resolvedTestRoot.StartsWith($resolvedTempRoot, [System.StringComparison]::OrdinalIgnoreCase) -and
        (Split-Path -Leaf $resolvedTestRoot).StartsWith('ModelFlow-LongRunGuard-Test-', [System.StringComparison]::Ordinal)) {
        Remove-Item -LiteralPath $resolvedTestRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
