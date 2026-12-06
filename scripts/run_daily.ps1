# Daily pipeline, run by Windows Task Scheduler on a PC in India.
# (GitHub's runners can't reach api.data.gov.in, so the schedule lives here.)
#
# Register it once (PowerShell, no admin needed):
#   $a = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File C:\dev\mandi-price-intelligence\scripts\run_daily.ps1"
#   $t = New-ScheduledTaskTrigger -Daily -At 10:00
#   $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
#   Register-ScheduledTask -TaskName "MandiDaily" -Action $a -Trigger $t -Settings $s
# (-StartWhenAvailable: if the PC was off at 10:00, run as soon as it's back on.
#  The battery flags matter on a laptop: by default Windows silently skips the
#  run when unplugged, and the task shows "has not run".)
#
# What it does: fetch -> clean -> forecast -> alert, then publish the small
# result tables (data/published/*.csv + summary.md) and push them to GitHub.
# The database itself (data/mandi.db, 60+ MB) stays local: see mandi/report.py.
# Logs go to data\logs\ (git-ignored), one UTF-8 file per day.

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
New-Item -ItemType Directory -Force data\logs | Out-Null
$log = Join-Path $root "data\logs\run_$(Get-Date -Format yyyy-MM-dd).log"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"   # write log lines as they happen, not all at exit
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8   # decode piped output (rupee sign, emoji) correctly

function Invoke-Logged([string]$commandLine) {
    # Run through cmd so stderr is plain text (Windows PowerShell 5.1 would wrap
    # every git progress line as a NativeCommandError) and the log stays UTF-8.
    "> $commandLine" | Out-File -Append -Encoding utf8 $log
    cmd /c "$commandLine 2>&1" | Out-File -Append -Encoding utf8 $log
    return $LASTEXITCODE
}

"=== $(Get-Date -Format s) pipeline ===" | Out-File -Append -Encoding utf8 $log
$pipelineExit = Invoke-Logged ".venv\Scripts\python.exe -m mandi.pipeline run --days 7"

# Publish results even if the fetch failed (the forecasts are rebuilt from the
# data we already have; run_info.csv shows the latest data date).
"=== $(Get-Date -Format s) publish ===" | Out-File -Append -Encoding utf8 $log
Invoke-Logged ".venv\Scripts\python.exe -m mandi.report --publish" | Out-Null
Invoke-Logged "git add data/published" | Out-Null
if ((Invoke-Logged "git diff --cached --quiet") -ne 0) {
    Invoke-Logged "git commit -m ""data: daily update $(Get-Date -Format yyyy-MM-dd)""" | Out-Null
    Invoke-Logged "git pull --rebase --autostash" | Out-Null
    Invoke-Logged "git push" | Out-Null
}
"=== $(Get-Date -Format s) done (pipeline exit $pipelineExit) ===" | Out-File -Append -Encoding utf8 $log
exit $pipelineExit
