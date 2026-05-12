# setup_scheduler.ps1
# Registers a Windows Task Scheduler job to run the daily data update
# at 09:00 every weekday (Mon-Fri), Bangkok time.
#
# Run once from an Administrator PowerShell:
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
#   .\setup_scheduler.ps1

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatchFile  = Join-Path $ProjectDir "update_schedule.bat"
$TaskName   = "SET_ValueDesk_DailyUpdate"

if (-not (Test-Path $BatchFile)) {
    Write-Error "update_schedule.bat not found at $BatchFile"
    exit 1
}

# Action: run the batch file via cmd
$Action  = New-ScheduledTaskAction `
    -Execute  "cmd.exe" `
    -Argument "/c `"$BatchFile`" >> `"$ProjectDir\update_log.txt`" 2>&1"

# Trigger: every weekday at 09:00 (SET closes ~16:30 BKK; 09:00 next morning is safe)
$Trigger = New-ScheduledTaskTrigger `
    -Weekly `
    -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday `
    -At "09:00"

# Settings
$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2)

# Register (overwrites existing task with the same name)
Register-ScheduledTask `
    -TaskName $TaskName `
    -Action   $Action `
    -Trigger  $Trigger `
    -Settings $Settings `
    -RunLevel Highest `
    -Force | Out-Null

Write-Host ""
Write-Host "Task registered: $TaskName" -ForegroundColor Green
Write-Host "Runs:  Mon-Fri at 09:00"
Write-Host "Log:   $ProjectDir\update_log.txt"
Write-Host ""
Write-Host "To run immediately:  Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "To remove:           Unregister-ScheduledTask -TaskName '$TaskName' -Confirm:`$false"
