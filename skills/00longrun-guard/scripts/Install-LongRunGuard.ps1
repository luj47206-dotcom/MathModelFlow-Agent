param(
    [ValidateRange(1,60)][int]$IntervalMinutes = 2,
    [string]$TaskName = 'ModelFlow-LongRunGuard',
    [string]$TaskRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'LongRun.Common.ps1')

if (-not (Get-Module -ListAvailable -Name ScheduledTasks)) { throw 'Windows ScheduledTasks module is unavailable.' }
$root = Get-LongRunRoot -TaskRoot $TaskRoot
New-Item -ItemType Directory -Path $root -Force | Out-Null
$scanner = Join-Path $PSScriptRoot 'Scan-LongTasks.ps1'
$arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$scanner`" -TaskRoot `"$root`""
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)
$settings = New-ScheduledTaskSettingsSet -Hidden -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 1) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$userId = if ($env:USERDOMAIN) { "$env:USERDOMAIN\$env:USERNAME" } else { $env:USERNAME }
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
$binding = [ordered]@{
    schema_version = 1
    task_name = $TaskName
    task_root = $root
    auto_enable_on_task_start = $true
    auto_disable_when_idle = $true
    updated_at_utc = Get-UtcTimestamp
}
Write-JsonAtomic -Value $binding -Path (Join-Path $root 'guard_schedule.json')
Set-LongRunGuardScheduleEnabled -TaskRoot $root -Enabled ((Get-LongRunActiveTaskCount -TaskRoot $root) -gt 0) | Out-Null
Get-ScheduledTask -TaskName $TaskName | Select-Object TaskName,State,TaskPath
