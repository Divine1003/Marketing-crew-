# local/start.ps1 — start local test mode in three steps.
# Run from the repo root:   powershell -ExecutionPolicy Bypass -File local\start.ps1
#
# 1) runs the real Scout -> Researcher -> Editor chain and prints it, so you can see the crew working
# 2) starts the crew backend in its own window (it seeds the in-memory database and serves the data,
#    and this is the window that prints your sign-in link)
# 3) starts the dashboard (frontend) in its own window
#
# Then open http://localhost:3000 and sign in with  dare@demo.test

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot   # repo root (local\ is one level down)
Set-Location $root

Write-Host "1/3  Running the crew chain (Scout -> Researcher -> Editor)..." -ForegroundColor Cyan
python -X utf8 local\demo_ledger.py

Write-Host "`n2/3  Starting the crew backend in a new window (watch it for your sign-in link)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit","-Command","Set-Location '$root'; python -X utf8 local\server.py"

Start-Sleep -Seconds 2

Write-Host "3/3  Starting the dashboard in a new window (first start compiles, ~10s)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit","-Command","Set-Location '$root\frontend'; npm run dev"

Write-Host "`nWhen both windows are ready:" -ForegroundColor Green
Write-Host "  1. open  http://localhost:3000"
Write-Host "  2. sign in with  dare@demo.test  and press 'Send me a link'"
Write-Host "  3. copy the SIGN-IN LINK from the BACKEND window and open it in the browser"
