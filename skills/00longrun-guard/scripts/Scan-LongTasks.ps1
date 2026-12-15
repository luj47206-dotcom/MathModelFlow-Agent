param(
    [string]$TaskRoot,
    [switch]$NoNotification,
    [switch]$PassThru
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

$root = Get-LongRunRoot -TaskRoot $TaskRoot
New-Item -ItemType Directory -Path $root -Force | Out-Null
$lock = $null
try {
    $lock = Enter-LongRunScanLock -TaskRoot $root
    if ($null -eq $lock) {
        if ($PassThru) { [pscustomobject]@{ result = 'SKIPPED_LOCKED'; task_root = $root } }
        exit 0
    }

    $results = @()
    foreach ($directory in Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue) {
        $manifestPath = Join-Path $directory.FullName 'manifest.json'
        $statePath = Join-Path $directory.FullName 'state.json'
        if (-not (Test-Path -LiteralPath $manifestPath) -or -not (Test-Path -LiteralPath $statePath)) { continue }
        try {
            $manifest = Read-JsonFile -Path $manifestPath
            $state = Read-JsonFile -Path $statePath
            if (Test-TerminalState -State ([string]$state.state)) { continue }

            $newState = [string]$state.state
            $reason = 'healthy'
            $notify = $false
            $level = 'info'
            $message = ''
            $lastHeartbeat = $null
            $diagnosisTrigger = $null
            $suspicion = [int](Get-OptionalProperty -Object $state -Name 'suspicion_count' -Default 0)
            $workerIdentity = Get-OptionalProperty -Object $state -Name 'worker_identity'
            $targetIdentity = Get-OptionalProperty -Object $state -Name 'target_identity'

            if ($null -ne $workerIdentity -and -not (Test-ProcessIdentity -Identity $workerIdentity)) {
                $newState = 'FAILED'
                $reason = 'worker process is absent or identity changed'
                $notify = $true
                $level = 'error'
                $message = ("Task '{0}' failed: guard worker disappeared." -f $manifest.name)
                $diagnosisTrigger = 'guard_worker_disappeared'
            } elseif ([string]$state.state -eq 'RETRY_WAIT') {
                $newState = 'RETRY_WAIT'
                $reason = 'worker is waiting to execute the single permitted retry'
                $suspicion = 0
            } elseif ($null -ne $targetIdentity -and -not (Test-ProcessIdentity -Identity $targetIdentity)) {
                $suspicion++
                if ($suspicion -ge 2) {
                    $newState = 'FAILED'
                    $reason = 'target process is absent and worker did not finalize state'
                    $notify = $true
                    $level = 'error'
                    $message = ("Task '{0}' failed: target process disappeared." -f $manifest.name)
                    $diagnosisTrigger = 'target_disappeared_without_finalization'
                } else {
                    $newState = 'SUSPECTED'
                    $reason = 'target process temporarily absent; waiting for worker finalization'
                }
            } elseif ([string]$manifest.heartbeat_mode -eq 'external') {
                $heartbeatPath = Join-Path $directory.FullName 'app_heartbeat.json'
                $stale = $true
                if (Test-Path -LiteralPath $heartbeatPath) {
                    try {
                        $heartbeat = Read-JsonFile -Path $heartbeatPath
                        $lastHeartbeat = [string]$heartbeat.updated_at_utc
                        $age = ([DateTime]::UtcNow - [DateTime]::Parse($lastHeartbeat).ToUniversalTime()).TotalSeconds
                        $stale = $age -gt [int]$manifest.heartbeat_timeout_seconds
                    } catch {
                        $reason = 'application heartbeat is unreadable'
                        $diagnosisTrigger = 'unreadable_application_heartbeat'
                    }
                }

                if ($stale) {
                    $suspicion++
                    if ($suspicion -ge [int]$manifest.suspicion_threshold) {
                        $newState = 'STALLED'
                        $reason = 'application heartbeat exceeded timeout for consecutive scans'
                        $notify = $true
                        $level = 'warning'
                        $message = ("Task '{0}' appears stalled; process was not terminated." -f $manifest.name)
                    } else {
                        $newState = 'SUSPECTED'
                        $reason = 'application heartbeat exceeded timeout'
                    }
                } else {
                    $suspicion = 0
                    $newState = 'RUNNING'
                    $reason = 'application heartbeat is fresh'
                }
            } else {
                $suspicion = 0
                if ([string]$state.state -eq 'SUSPECTED') { $newState = 'RUNNING' }
                $reason = 'process identities are healthy'
            }

            $extra = @{ suspicion_count = $suspicion; last_scan_at_utc = Get-UtcTimestamp }
            if ($lastHeartbeat) { $extra['last_app_heartbeat_at_utc'] = $lastHeartbeat }
            $updated = Set-LongRunState -TaskDirectory $directory.FullName -NewState $newState -Reason $reason -Extra $extra

            if ($diagnosisTrigger -and $newState -in @('FAILED','STALLED')) {
                New-LongRunDiagnosisRequest -TaskDirectory $directory.FullName -Trigger $diagnosisTrigger -Reason $reason | Out-Null
            }

            if ($notify) {
                $alert = New-LongRunAlert -TaskDirectory $directory.FullName -Level $level -Message $message
                if (-not $NoNotification -and -not [bool]$manifest.suppress_notification) {
                    & (Join-Path $PSScriptRoot 'Send-LongRunNotification.ps1') -Title ("ModelFlow LongRun: {0}" -f $manifest.name) -Message $message -Level $level
                }
            }
            $results += [pscustomobject]@{ task_id = $manifest.task_id; name = $manifest.name; state = $updated.state; reason = $updated.reason }
        } catch {
            $results += [pscustomobject]@{ task_id = $directory.Name; name = $directory.Name; state = 'SCAN_ERROR'; reason = $_.Exception.Message }
        }
    }
    if ((Get-LongRunActiveTaskCount -TaskRoot $root) -eq 0) {
        Set-LongRunGuardScheduleEnabled -TaskRoot $root -Enabled $false | Out-Null
    }
    if ($PassThru) { $results }
} finally {
    if ($null -ne $lock) { $lock.Dispose() }
}
