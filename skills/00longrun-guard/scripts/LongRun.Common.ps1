Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-LongRunRoot {
    param([string]$TaskRoot)
    if ($TaskRoot) { return [System.IO.Path]::GetFullPath($TaskRoot) }
    if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA is not defined.' }
    return (Join-Path $env:LOCALAPPDATA 'ModelFlow\LongRun')
}

function Get-UtcTimestamp {
    return [DateTime]::UtcNow.ToString('o')
}

function Write-JsonAtomic {
    param(
        [Parameter(Mandatory=$true)]$Value,
        [Parameter(Mandatory=$true)][string]$Path
    )
    $directory = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $directory)) {
        New-Item -ItemType Directory -Path $directory -Force | Out-Null
    }
    $temporary = Join-Path $directory ('.tmp-' + [Guid]::NewGuid().ToString('N') + '.json')
    $json = $Value | ConvertTo-Json -Depth 20
    [System.IO.File]::WriteAllText($temporary, $json, (New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temporary -Destination $Path -Force
}

function Read-JsonFile {
    param([Parameter(Mandatory=$true)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { throw "Missing JSON file: $Path" }
    return (Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function Get-OptionalProperty {
    param(
        $Object,
        [Parameter(Mandatory=$true)][string]$Name,
        $Default = $null
    )
    if ($null -eq $Object) { return $Default }
    $property = $Object.PSObject.Properties[$Name]
    if ($null -eq $property) { return $Default }
    return $property.Value
}

function Get-ProcessIdentity {
    param([Parameter(Mandatory=$true)][int]$ProcessId)
    try {
        $process = Get-Process -Id $ProcessId -ErrorAction Stop
        return [ordered]@{
            pid = $ProcessId
            start_time_utc = $process.StartTime.ToUniversalTime().ToString('o')
            process_name = $process.ProcessName
        }
    } catch {
        return $null
    }
}

function Test-ProcessIdentity {
    param($Identity)
    if ($null -eq $Identity) { return $false }
    $current = Get-ProcessIdentity -ProcessId ([int]$Identity.pid)
    if ($null -eq $current) { return $false }
    try {
        $expectedTime = [DateTime]::Parse([string]$Identity.start_time_utc).ToUniversalTime()
        $currentTime = [DateTime]::Parse([string]$current.start_time_utc).ToUniversalTime()
        return ([Math]::Abs(($currentTime - $expectedTime).TotalSeconds) -lt 1.0)
    } catch {
        return $false
    }
}

function Convert-StateToOrdered {
    param($State)
    $result = [ordered]@{}
    foreach ($property in $State.PSObject.Properties) {
        $result[$property.Name] = $property.Value
    }
    return $result
}

function Set-LongRunState {
    param(
        [Parameter(Mandatory=$true)][string]$TaskDirectory,
        [Parameter(Mandatory=$true)][string]$NewState,
        [Parameter(Mandatory=$true)][string]$Reason,
        [hashtable]$Extra = @{}
    )
    $statePath = Join-Path $TaskDirectory 'state.json'
    $old = if (Test-Path -LiteralPath $statePath) { Read-JsonFile -Path $statePath } else { $null }
    $state = if ($null -ne $old) { Convert-StateToOrdered -State $old } else { [ordered]@{} }
    $now = Get-UtcTimestamp
    $history = @()
    $oldHistory = Get-OptionalProperty -Object $old -Name 'state_history'
    if ($null -ne $oldHistory) { $history = @($oldHistory) }
    $oldState = Get-OptionalProperty -Object $old -Name 'state'
    $previous = if ($oldState) { [string]$oldState } else { $null }
    if ($previous -ne $NewState -or $Reason -ne 'heartbeat refresh') {
        $history += [ordered]@{
            at_utc = $now
            from = $previous
            to = $NewState
            reason = $Reason
        }
    }
    $state['schema_version'] = 1
    $state['task_id'] = Split-Path -Leaf $TaskDirectory
    $state['state'] = $NewState
    $state['reason'] = $Reason
    $state['updated_at_utc'] = $now
    $state['state_history'] = $history
    foreach ($key in $Extra.Keys) { $state[$key] = $Extra[$key] }
    Write-JsonAtomic -Value $state -Path $statePath
    return [pscustomobject]$state
}

function New-LongRunAlert {
    param(
        [Parameter(Mandatory=$true)][string]$TaskDirectory,
        [Parameter(Mandatory=$true)][string]$Level,
        [Parameter(Mandatory=$true)][string]$Message
    )
    $alerts = Join-Path $TaskDirectory 'alerts'
    New-Item -ItemType Directory -Path $alerts -Force | Out-Null
    $alert = [ordered]@{
        schema_version = 1
        task_id = Split-Path -Leaf $TaskDirectory
        level = $Level
        message = $Message
        created_at_utc = Get-UtcTimestamp
    }
    $name = ([DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,8) + '.json')
    Write-JsonAtomic -Value $alert -Path (Join-Path $alerts $name)
    return [pscustomobject]$alert
}

function New-LongRunDiagnosisRequest {
    param(
        [Parameter(Mandatory=$true)][string]$TaskDirectory,
        [Parameter(Mandatory=$true)][string]$Trigger,
        [Parameter(Mandatory=$true)][string]$Reason,
        [string]$ErrorClass,
        [int]$ExitCode = [int]::MinValue
    )
    $manifest = Read-JsonFile -Path (Join-Path $TaskDirectory 'manifest.json')
    $policy = Get-OptionalProperty -Object $manifest -Name 'diagnosis_policy'
    if ($null -ne $policy -and -not [bool](Get-OptionalProperty -Object $policy -Name 'enabled' -Default $true)) {
        return $null
    }
    $request = [ordered]@{
        schema_version = 1
        task_id = [string]$manifest.task_id
        status = 'pending_codex_readonly_diagnosis'
        trigger = $Trigger
        reason = $Reason
        error_class = if ($ErrorClass) { $ErrorClass } else { $null }
        exit_code = if ($ExitCode -eq [int]::MinValue) { $null } else { $ExitCode }
        requested_at_utc = Get-UtcTimestamp
        evidence_command = 'Get-LongRunDiagnosticBundle.ps1'
        allowed_recommendations = @('resume_recommended','manual_intervention_required','observe')
        mutation_allowed = $false
        automatic_recovery_authorized = $false
    }
    Write-JsonAtomic -Value $request -Path (Join-Path $TaskDirectory 'diagnosis_request.json')
    return [pscustomobject]$request
}

function Test-TerminalState {
    param([string]$State)
    return $State -in @('SUCCEEDED','FAILED','STALLED','CANCELLED','ABORTED')
}

function Enter-LongRunScanLock {
    param(
        [Parameter(Mandatory=$true)][string]$TaskRoot,
        [ValidateRange(0,60)][int]$WaitSeconds = 0
    )
    $lockPath = Join-Path $TaskRoot 'scan.lock'
    $deadline = (Get-Date).AddSeconds($WaitSeconds)
    do {
        try {
            return (New-Object System.IO.FileStream($lockPath, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None))
        } catch [System.IO.IOException] {
            if ($WaitSeconds -eq 0 -or (Get-Date) -ge $deadline) { return $null }
            Start-Sleep -Milliseconds 100
        }
    } while ($true)
}

function Get-LongRunScheduleBinding {
    param([Parameter(Mandatory=$true)][string]$TaskRoot)
    $root = [System.IO.Path]::GetFullPath($TaskRoot)
    $path = Join-Path $root 'guard_schedule.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    try {
        $binding = Read-JsonFile -Path $path
        if ([int]$binding.schema_version -ne 1) { return $null }
        if ([System.IO.Path]::GetFullPath([string]$binding.task_root) -ne $root) { return $null }
        if (-not [string]$binding.task_name) { return $null }
        return $binding
    } catch {
        return $null
    }
}

function Get-LongRunActiveTaskCount {
    param([Parameter(Mandatory=$true)][string]$TaskRoot)
    $count = 0
    foreach ($directory in Get-ChildItem -LiteralPath $TaskRoot -Directory -ErrorAction SilentlyContinue) {
        $statePath = Join-Path $directory.FullName 'state.json'
        if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) { continue }
        try {
            $state = Read-JsonFile -Path $statePath
            if (-not (Test-TerminalState -State ([string]$state.state))) { $count++ }
        } catch {}
    }
    return $count
}

function Set-LongRunGuardScheduleEnabled {
    param(
        [Parameter(Mandatory=$true)][string]$TaskRoot,
        [Parameter(Mandatory=$true)][bool]$Enabled
    )
    $binding = Get-LongRunScheduleBinding -TaskRoot $TaskRoot
    if ($null -eq $binding) { return $false }
    if (-not (Get-Module -ListAvailable -Name ScheduledTasks)) { return $false }
    $task = Get-ScheduledTask -TaskName ([string]$binding.task_name) -ErrorAction SilentlyContinue
    if ($null -eq $task) { return $false }
    if ($Enabled) {
        if ([string]$task.State -eq 'Disabled') { Enable-ScheduledTask -TaskName ([string]$binding.task_name) | Out-Null }
    } else {
        if ([string]$task.State -ne 'Disabled') { Disable-ScheduledTask -TaskName ([string]$binding.task_name) | Out-Null }
    }
    return $true
}
