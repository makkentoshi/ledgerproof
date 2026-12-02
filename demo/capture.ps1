# Re-shoot the real product surfaces for the demo video once the UI settles.
# Run from D:\everything\Everyday\ledgerproof:   powershell -File demo\capture.ps1
# Then set the matching keys in demo\video\src\shots.ts and re-render.
$ErrorActionPreference = "Stop"
$root  = Split-Path -Parent $PSScriptRoot          # ...\ledgerproof
$shots = Join-Path $PSScriptRoot "video\public\shots"
$run   = Join-Path $root "out\demo_video"
$py    = Join-Path $root ".venv\Scripts\python.exe"
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
New-Item -ItemType Directory -Force $shots | Out-Null

Push-Location $root
$env:PYTHONIOENCODING = "utf-8"
# Offline run is reproducible once sample_data\november_close\cached_trace.json exists.
& $py -m ledgerproof run --offline --out $run | Out-File -Encoding utf8 (Join-Path $shots "run.txt")
& $py -m ledgerproof eval                     | Out-File -Encoding utf8 (Join-Path $shots "eval.txt")
Pop-Location

# report.html, full page at 1440 px wide (Engine scene scrolls it, Outputs uses it too)
$report = (Join-Path $run "report.html") -replace '\\', '/'
& $chrome --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 `
  --window-size=1440,3200 --screenshot="$(Join-Path $shots 'report.png')" "file:///$report" 2>$null

Write-Host "Shots in $shots. run.txt / eval.txt hold the real terminal text for RUN_LINES / EVAL_ROWS in src\data.ts."
Write-Host "XLSX / .eml / Claude Code screens: take screenshots at 1420x700 and save as xlsxSummary.png, xlsxAudit.png, emlDispute.png, csvImport.png, claudeCode.png."
