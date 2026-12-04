# Daily pipeline for Windows Task Scheduler (fallback if GitHub's runners
# can't reach data.gov.in). Register it once, from the project folder:
#
#   $a = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File C:\dev\mandi-price-intelligence\scripts\run_daily.ps1"
#   $t = New-ScheduledTaskTrigger -Daily -At 10:00
#   Register-ScheduledTask -TaskName "MandiDaily" -Action $a -Trigger $t
#
# Logs go to data\logs\.

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
New-Item -ItemType Directory -Force data\logs | Out-Null
$log = "data\logs\run_$(Get-Date -Format yyyy-MM-dd).log"
& .\.venv\Scripts\python.exe -m mandi.pipeline run --days 7 *>> $log
exit $LASTEXITCODE
