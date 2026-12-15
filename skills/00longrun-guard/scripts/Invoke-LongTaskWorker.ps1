param(
    [Parameter(Mandatory=$true)][string]$TaskDirectory
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

function ConvertTo-WindowsCommandLine {
    param([object[]]$Arguments)
    $quoted = @()
    foreach ($argument in @($Arguments)) {
        $value = [string]$argument
        if ($value -notmatch '[\s"]') {
            $quoted += $value
        } else {
            $escaped = $value -replace '(\\*)"', '$1$1\"'
            $escaped = $escaped -replace '(\\+)$', '$1$1'
            $quoted += ('"' + $escaped + '"')
        }
    }
    return ($quoted -join ' ')
}

function Get-TransientFailureClass {
    param([string]$ErrorText)
    $rules = @(
        @{ class = 'rate_limit'; pattern = '(?i)(\b429\b|too many requests|rate[ -]?limit)' },
        @{ class = 'service_unavailable'; pattern = '(?i)(\b50[234]\b|bad gateway|service unavailable|gateway timeout)' },
        @{ class = 'connection_reset'; pattern = '(?i)(connection reset|connection aborted|remote end closed|temporarily unavailable|temporary failure)' },
        @{ class = 'timeout'; pattern = '(?i)(timed out|timeout|operation has timed out)' }
    )
    foreach ($rule in $rules) {
        if ($ErrorText -match $rule.pattern) { return [string]$rule.class }
    }
    return $null
}

function Test-RecoveryCheckpoint {
    param(
        [string]$CheckpointPath,
        [string]$WorkingDirectory
    )
    $result = [ordered]@{ valid = $false; path = $CheckpointPath; reason = '' }
    if (-not $CheckpointPath) {
        $result.reason = 'checkpoint path is missing'
        return [pscustomobject]$result
    }
    try {
        $resolved = if ([System.IO.Path]::IsPathRooted($CheckpointPath)) {
            [System.IO.Path]::GetFullPath($CheckpointPath)
        } else {
            [System.IO.Path]::GetFullPath((Join-Path $WorkingDirectory $CheckpointPath))
        }
        $result.path = $resolved
        if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) {
            $result.reason = 'checkpoint file does not exist'
            return [pscustomobject]$result
        }
        $file = Get-Item -LiteralPath $resolved
        if ($file.Length -le 0) {
            $result.reason = 'checkpoint file is empty'
            return [pscustomobject]$result
        }
        if ($file.Extension -ieq '.json') {
            Get-Content -LiteralPath $resolved -Raw -Encoding UTF8 | ConvertFrom-Json | Out-Null
        }
        $result.valid = $true
        $result.reason = 'checkpoint exists, is nonempty, and passed format validation'
        return [pscustomobject]$result
    } catch {
        $result.reason = ('checkpoint validation failed: ' + $_.Exception.Message)
        return [pscustomobject]$result
    }
}

function Invoke-TargetAttempt {
    param(
        [Parameter(Mandatory=$true)][string]$FilePath,
        [object[]]$ArgumentList,
        [Parameter(Mandatory=$true)][int]$Attempt,
        [Parameter(Mandatory=$true)][string]$AttemptKind
    )
    $startInfo = New-Object System.Diagnostics.ProcessStartInfo
    $startInfo.FileName = $FilePath
    $startInfo.WorkingDirectory = [string]$manifest.working_directory
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.Arguments = ConvertTo-WindowsCommandLine -Arguments @($ArgumentList)

    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $startInfo
    if (-not $process.Start()) { throw 'Target process failed to start.' }
    $targetIdentity = Get-ProcessIdentity -ProcessId $process.Id

    Set-LongRunState -TaskDirectory $TaskDirectory -NewState 'RUNNING' -Reason ("$AttemptKind attempt $Attempt started") -Extra @{
        worker_identity = $workerIdentity
        target_identity = $targetIdentity
        started_at_utc = Get-UtcTimestamp
        suspicion_count = 0
        attempt = $Attempt
        max_attempts = $maxAttempts
    } | Out-Null

    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    $process.WaitForExit()
    $stdout = $stdoutTask.Result
    $stderr = $stderrTask.Result
    $attemptLabel = $Attempt.ToString('000')
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText((Join-Path $TaskDirectory ("attempt_${attemptLabel}_stdout.log")), $stdout, $utf8)
    [System.IO.File]::WriteAllText((Join-Path $TaskDirectory ("attempt_${attemptLabel}_stderr.log")), $stderr, $utf8)
    $header = "===== attempt $Attempt ($AttemptKind) =====`r`n"
    [System.IO.File]::AppendAllText((Join-Path $TaskDirectory 'stdout.log'), ($header + $stdout + "`r`n"), $utf8)
    [System.IO.File]::AppendAllText((Join-Path $TaskDirectory 'stderr.log'), ($header + $stderr + "`r`n"), $utf8)

    return [pscustomobject]@{
        exit_code = $process.ExitCode
        stdout = $stdout
        stderr = $stderr
        target_identity = $targetIdentity
        finished_at_utc = Get-UtcTimestamp
    }
}

$manifest = Read-JsonFile -Path (Join-Path $TaskDirectory 'manifest.json')
$workerIdentity = Get-ProcessIdentity -ProcessId $PID
$policy = Get-OptionalProperty -Object $manifest -Name 'recovery_policy'
$recoveryEnabled = $false
if ($null -ne $policy) { $recoveryEnabled = [bool](Get-OptionalProperty -Object $policy -Name 'enabled' -Default $false) }
$maxAttempts = if ($recoveryEnabled) { 2 } else { 1 }

Set-LongRunState -TaskDirectory $TaskDirectory -NewState 'STARTING' -Reason 'worker started' -Extra @{
    worker_identity = $workerIdentity
    suspicion_count = 0
    attempt = 0
    max_attempts = $maxAttempts
} | Out-Null

$env:MODELFLOW_LONGRUN_TASK_ID = [string]$manifest.task_id
$env:MODELFLOW_LONGRUN_TASK_DIR = $TaskDirectory

try {
    $first = Invoke-TargetAttempt -FilePath ([string]$manifest.file_path) -ArgumentList @($manifest.argument_list) -Attempt 1 -AttemptKind 'initial'
    $final = $first
    $recovered = $false
    $failureClass = if ($first.exit_code -ne 0) { Get-TransientFailureClass -ErrorText ([string]$first.stderr) } else { $null }
    $checkpoint = [pscustomobject]@{ valid = $false; path = $null; reason = 'recovery not evaluated' }

    if ($first.exit_code -ne 0 -and $recoveryEnabled) {
        $checkpoint = Test-RecoveryCheckpoint -CheckpointPath ([string](Get-OptionalProperty -Object $policy -Name 'checkpoint_path')) -WorkingDirectory ([string]$manifest.working_directory)
        $resumeSafe = [bool](Get-OptionalProperty -Object $policy -Name 'resume_safe_confirmed' -Default $false)
        $resumeFile = [string](Get-OptionalProperty -Object $policy -Name 'resume_file_path')
        if ($failureClass -and $checkpoint.valid -and $resumeSafe -and $resumeFile) {
            Set-LongRunState -TaskDirectory $TaskDirectory -NewState 'RETRY_WAIT' -Reason ("transient failure '$failureClass' passed recovery gates") -Extra @{
                worker_identity = $workerIdentity
                target_identity = $null
                exit_code = $first.exit_code
                attempt = 1
                max_attempts = 2
                last_error_class = $failureClass
                checkpoint_validation = $checkpoint
                recovery_performed = $false
            } | Out-Null
            $retryAlert = New-LongRunAlert -TaskDirectory $TaskDirectory -Level 'warning' -Message ("Task '{0}' hit {1}; one checkpoint recovery will run." -f $manifest.name, $failureClass)
            if (-not [bool]$manifest.suppress_notification) {
                & (Join-Path $PSScriptRoot 'Send-LongRunNotification.ps1') -Title ("ModelFlow LongRun: {0}" -f $manifest.name) -Message $retryAlert.message -Level 'warning'
            }
            Start-Sleep -Seconds ([int](Get-OptionalProperty -Object $policy -Name 'retry_delay_seconds' -Default 60))
            $final = Invoke-TargetAttempt -FilePath $resumeFile -ArgumentList @((Get-OptionalProperty -Object $policy -Name 'resume_argument_list' -Default @())) -Attempt 2 -AttemptKind 'resume'
            $recovered = $final.exit_code -eq 0
        }
    }

    if ($final.exit_code -eq 0) {
        $reason = if ($recovered) { 'resume command exited with code 0 after one rule recovery' } else { 'target exited with code 0' }
        Set-LongRunState -TaskDirectory $TaskDirectory -NewState 'SUCCEEDED' -Reason $reason -Extra @{
            worker_identity = $workerIdentity
            target_identity = $final.target_identity
            exit_code = 0
            finished_at_utc = $final.finished_at_utc
            attempt = if ($recovered) { 2 } else { 1 }
            max_attempts = $maxAttempts
            last_error_class = $failureClass
            checkpoint_validation = $checkpoint
            recovery_performed = $recovered
        } | Out-Null
        $alert = New-LongRunAlert -TaskDirectory $TaskDirectory -Level 'success' -Message ("Task '{0}' completed successfully{1}." -f $manifest.name, $(if ($recovered) { ' after one rule recovery' } else { '' }))
    } else {
        $denialReason = if (-not $recoveryEnabled) {
            'recovery disabled'
        } elseif (-not $failureClass) {
            'failure is not in the transient whitelist'
        } elseif (-not $checkpoint.valid) {
            [string]$checkpoint.reason
        } elseif ($final -ne $first) {
            'single permitted recovery also failed'
        } else {
            'recovery gates were not satisfied'
        }
        Set-LongRunState -TaskDirectory $TaskDirectory -NewState 'FAILED' -Reason ("target exited with code $($final.exit_code); $denialReason") -Extra @{
            worker_identity = $workerIdentity
            target_identity = $final.target_identity
            exit_code = $final.exit_code
            finished_at_utc = $final.finished_at_utc
            attempt = if ($final -ne $first) { 2 } else { 1 }
            max_attempts = $maxAttempts
            last_error_class = $failureClass
            checkpoint_validation = $checkpoint
            recovery_performed = ($final -ne $first)
        } | Out-Null
        if (-not $failureClass) {
            New-LongRunDiagnosisRequest -TaskDirectory $TaskDirectory -Trigger 'unknown_target_failure' `
                -Reason $denialReason -ExitCode ([int]$final.exit_code) | Out-Null
        }
        $alert = New-LongRunAlert -TaskDirectory $TaskDirectory -Level 'error' -Message ("Task '{0}' failed with exit code {1}; {2}." -f $manifest.name, $final.exit_code, $denialReason)
    }

    if (-not [bool]$manifest.suppress_notification) {
        & (Join-Path $PSScriptRoot 'Send-LongRunNotification.ps1') -Title ("ModelFlow LongRun: {0}" -f $manifest.name) -Message $alert.message -Level $alert.level
    }
} catch {
    $message = $_.Exception.Message
    Set-LongRunState -TaskDirectory $TaskDirectory -NewState 'FAILED' -Reason 'worker exception' -Extra @{
        worker_identity = $workerIdentity
        error_message = $message
        finished_at_utc = Get-UtcTimestamp
    } | Out-Null
    Add-Content -LiteralPath (Join-Path $TaskDirectory 'stderr.log') -Value $message -Encoding UTF8
    try {
        New-LongRunDiagnosisRequest -TaskDirectory $TaskDirectory -Trigger 'guard_worker_exception' -Reason $message | Out-Null
    } catch {}
    $alert = New-LongRunAlert -TaskDirectory $TaskDirectory -Level 'error' -Message ("LongRun worker failed: $message")
    if (-not [bool]$manifest.suppress_notification) {
        & (Join-Path $PSScriptRoot 'Send-LongRunNotification.ps1') -Title ("ModelFlow LongRun: {0}" -f $manifest.name) -Message $alert.message -Level 'error'
    }
    exit 1
}
