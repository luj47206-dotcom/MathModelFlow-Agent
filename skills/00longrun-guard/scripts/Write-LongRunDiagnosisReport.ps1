param(
    [Parameter(Mandatory=$true)][string]$TaskDirectory,
    [Parameter(Mandatory=$true)][ValidateSet('transient_candidate','environment','resource','process','data_or_model','inconclusive')][string]$FindingClass,
    [Parameter(Mandatory=$true)][ValidateSet('resume_recommended','manual_intervention_required','observe')][string]$Recommendation,
    [Parameter(Mandatory=$true)][ValidateSet('high','medium','low')][string]$Confidence,
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$Summary,
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$Rationale,
    [string[]]$Evidence = @()
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

$TaskDirectory = [System.IO.Path]::GetFullPath($TaskDirectory)
$manifest = Read-JsonFile -Path (Join-Path $TaskDirectory 'manifest.json')
$state = Read-JsonFile -Path (Join-Path $TaskDirectory 'state.json')
$requestPath = Join-Path $TaskDirectory 'diagnosis_request.json'
if (-not (Test-Path -LiteralPath $requestPath)) { throw 'diagnosis_request.json is required before writing a Codex diagnosis report.' }
$request = Read-JsonFile -Path $requestPath
$policy = Get-OptionalProperty -Object $manifest -Name 'recovery_policy'
$recoveryConfigured = ($null -ne $policy -and [bool](Get-OptionalProperty -Object $policy -Name 'enabled' -Default $false))
$resumeSafe = ($recoveryConfigured -and [bool](Get-OptionalProperty -Object $policy -Name 'resume_safe_confirmed' -Default $false))
$checkpointPath = if ($recoveryConfigured) { [string](Get-OptionalProperty -Object $policy -Name 'checkpoint_path') } else { $null }
$checkpointExists = $false
if ($checkpointPath) {
    $resolvedCheckpoint = if ([System.IO.Path]::IsPathRooted($checkpointPath)) { [System.IO.Path]::GetFullPath($checkpointPath) } else { [System.IO.Path]::GetFullPath((Join-Path ([string]$manifest.working_directory) $checkpointPath)) }
    $checkpointExists = Test-Path -LiteralPath $resolvedCheckpoint -PathType Leaf
}
if ($Recommendation -eq 'resume_recommended' -and -not ($recoveryConfigured -and $resumeSafe -and $checkpointExists)) {
    throw 'resume_recommended requires configured recovery, confirmed resume safety, and an existing checkpoint.'
}

$report = [ordered]@{
    schema_version = 1
    task_id = [string]$manifest.task_id
    generated_at_utc = Get-UtcTimestamp
    generated_by = 'Codex readonly diagnosis'
    request_trigger = [string]$request.trigger
    observed_state = [string]$state.state
    finding_class = $FindingClass
    confidence = $Confidence
    summary = $Summary
    rationale = $Rationale
    evidence = @($Evidence)
    recommendation = $Recommendation
    recovery_gates = [ordered]@{
        recovery_configured = $recoveryConfigured
        resume_safe_confirmed = $resumeSafe
        checkpoint_exists = $checkpointExists
    }
    recovery_authorized = $false
    process_mutation_performed = $false
    workflow_state_changed = $false
    human_confirmation_required = ($Recommendation -ne 'observe')
}
Write-JsonAtomic -Value $report -Path (Join-Path $TaskDirectory 'diagnosis_report.json')
[pscustomobject]$report
