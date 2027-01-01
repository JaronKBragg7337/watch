# Grok Build (desk) - Meridian desk / blind-spot check (Claude Code 2026-10-18). SuperGrok meter, not Claude's.
$ErrorActionPreference = "Continue"
Set-Location "C:\Users\lilli\Projects\watch"
git pull --rebase 2>&1 | Out-Null
$day = (Get-Date).ToString("yyyy-MM-dd")
$prompt = "Read the file grok/TASK.txt in this folder and do exactly what it says. Today is $day. Write the file and stop; the caller commits and pushes."
$log = Join-Path $env:TEMP "watch-grok-desk-run.log"
# 1/1/2027 (Claude; Jaron: "Isn't grok bot app still on MSI?"): the MSI's Grok command line can't see SuperGrok (xAI account mix-up:
# one email, more than one account). The Grok Bot app runs on the ACS account that HAS SuperGrok, so Satya's twin writes this desk
# itself (a routine before this task, saving grok/<day>.md through the MSI connector). If that file is already here, don't run the
# command line over it: just commit and push it below.
if (Test-Path "grok\$day.md") { Set-Content -Path $log -Value "grok\$day.md already written by the Grok Bot app - pushing it" }
else {
& "$env:USERPROFILE\.grok\bin\grok.exe" -p $prompt --always-approve --max-turns 60 --no-memory > $log 2>&1
# 12/30/2026 (Claude): two Grok sign-ins (acs, heartbeat) live in ~/.grok/accounts; on a usage-limit / 402 error,
# swap to the other account and try once more, without Jaron. Then save the live sign-in back (keeps tokens fresh).
$acct = "C:\Users\lilli\AI-Shared\tools\grok_accounts.py"
$limitHit = (Select-String -Path $log -Pattern 'usage limit|balance exhausted|402' -Quiet)
if ($limitHit) {
    $before = (& python $acct current | Out-String).Trim()
    & python $acct other | Out-Null
    if ($LASTEXITCODE -eq 0) {
        & "$env:USERPROFILE\.grok\bin\grok.exe" -p $prompt --always-approve --max-turns 60 --no-memory > $log 2>&1
        # 12/31: if the other account is not signed in (expired copy) or also out, go back to the one that was live
        if ((Select-String -Path $log -Pattern 'Not signed in|usage limit|balance exhausted|402' -Quiet) -and $before) { & python $acct use $before | Out-Null }
    }
}
& python $acct save | Out-Null
}
$ok = Test-Path "grok\$day.md"
$tail = if ($ok) { "wrote grok\$day.md" } else { "NO FILE; last log line: " + ((Get-Content $log -Tail 1) -join " ") }
Add-Content -Path "collectors\grok_runs.log" -Value ("{0} | desk | {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $tail)
git add -A
git commit -m "watch: grok (desk) $day" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>&1 | Out-Null
git push 2>&1 | Out-Null
