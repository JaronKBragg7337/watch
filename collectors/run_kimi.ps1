# First Light (Kimi, Eastern Hemisphere desk) - runs kimi/TASK.txt headless with the Kimi Code CLI on Jaron's Allegretto plan
# (logged in 2026-10-09; RECONNECT.md section 8). Live web search is built in. Registered as "Watch Kimi First Light", daily 03:00 (moved from 06:30 on 2026-10-15).
$ErrorActionPreference = "Continue"
Set-Location "C:\Users\lilli\Projects\watch"
git pull --rebase 2>&1 | Out-Null
$day = (Get-Date).ToString("yyyy-MM-dd")
# Short one-line prompt: Windows PowerShell 5 mangles long multi-line args with quotes to native exes (10/10 run failed: "unknown command Eastern").
$prompt = "Read the file kimi/TASK.txt in this folder and do exactly what it says. Today is $day. Write the file kimi/$day.md and stop; the caller commits and pushes."
$log = Join-Path $env:TEMP "watch-kimi-run.log"
& "$env:USERPROFILE\.kimi-code\bin\kimi.exe" -p $prompt > $log 2>&1
$ok = Test-Path "kimi\$day.md"
# 12/2/2026 (Claude): if Kimi's plan has lapsed (403 "does not have access to Kimi Code"), a stand-in writes this desk from the same
# TASK.txt, labeled on line 2. Jaron 12/2 7:23 PM: "Grok can't just cover Kimi. Kimi has sources grok or any American AI doesn't
# have." So DeepSeek goes FIRST: its own search engine reads Chinese and other local-language sources (collectors/first_light_deepseek.py).
# Grok Build only if DeepSeek fails. Turns itself off: once Kimi runs again, Kimi writes the file and none of this fires.
$standin = ""
if (-not $ok) {
  $why = (Get-Content $log -Raw -ErrorAction SilentlyContinue) + " " + ((Get-ChildItem "$env:USERPROFILE\.kimi-code\sessions" -Recurse -Filter wire.jsonl -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1 | Get-Content -Raw -ErrorAction SilentlyContinue))
  if ($why -match "does not have access to Kimi Code|provider\.auth_error|failed to run prompt") {
    $env:PYTHONIOENCODING = "utf-8"
    $dlog = Join-Path $env:TEMP "watch-kimi-standin-deepseek.log"
    & "C:\Users\lilli\scoop\apps\python312\current\python.exe" collectors\first_light_deepseek.py $day > $dlog 2>&1
    if (Test-Path "kimi\$day.md") { $ok = $true; $standin = "DeepSeek" }
  }
  if ((-not $ok) -and ($why -match "does not have access to Kimi Code|provider\.auth_error|failed to run prompt")) {
    $sp ="Read the file kimi/TASK.txt in this folder and do exactly what it says. Today is $day. Write the file kimi/$day.md and stop. You are Grok Build standing in for this desk tonight because the Kimi plan lapsed on 12/2/2026. Put this line right under the title of the file: STAND-IN - written by Grok Build from the same task because the Kimi plan lapsed 12/2. This is not Kimi own view."
    $glog = Join-Path $env:TEMP "watch-kimi-standin.log"
    & "$env:USERPROFILE\.grok\bin\grok.exe" -p $sp --always-approve --max-turns 60 --no-memory > $glog 2>&1
    $ok = Test-Path "kimi\$day.md"; if ($ok) { $standin = "Grok Build" }
    if (-not $ok) { $log = $glog }
  }
}
$tail = if ($ok) { "wrote kimi/$day.md ($((Get-Item "kimi\$day.md").Length) bytes)" + $(if ($standin) { " - STAND-IN by $standin (Kimi plan lapsed)" } else { "" }) } else { "NO FILE; last log line: " + ((Get-Content $log -Tail 1) -join " ") }
Add-Content -Path "collectors\kimi_runs.log" -Value ("{0} | {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $tail)
if ($ok) { python collectors\first_light_adds.py $day 2>&1 | Out-Null }
git add -A
git commit -m "watch: kimi (First Light) $day" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>&1 | Out-Null
git push 2>&1 | Out-Null
