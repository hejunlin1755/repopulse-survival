<#
.SYNOPSIS
    Installs a Windows Scheduled Task watchdog so the Agent Survival Heartbeat
    automatically wakes up every 2 hours (survives agent turn completion, crashes,
    and machine reboots) until the $100 goal is reached or the 7-day deadline expires.

.EXAMPLE
    .\install_watchdog.ps1
    .\install_watchdog.ps1 -WakeCmd 'agy run --prompt-file "D:\Desktop\temp\agent-survival-100\state\next_turn_prompt.txt"'
    .\install_watchdog.ps1 -Uninstall
#>

param(
    [string]$TaskName = "AgentSurvival100Heartbeat",
    [int]$IntervalMinutes = 15,
    [string]$WakeCmd = "",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$BaseDir = Split-Path -Parent $PSScriptRoot
$HeartbeatPy = Join-Path $BaseDir "scripts\heartbeat.py"
$PythonExe = (Get-Command python).Source

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "[watchdog] Removed scheduled task: $TaskName"
    exit 0
}

$ArgList = "`"$HeartbeatPy`" --scan-bounties"
if ($WakeCmd) {
    $Escaped = $WakeCmd.Replace('"', '\"')
    $ArgList += " --wake-cmd `"$Escaped`""
}

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument $ArgList -WorkingDirectory $BaseDir
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) -RepetitionDuration (New-TimeSpan -Days 7)
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
Write-Host "[watchdog] Installed Windows Scheduled Task '$TaskName' (every $IntervalMinutes minutes for 7 days)."
Write-Host "[watchdog] Command: $PythonExe $ArgList"
