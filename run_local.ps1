# PaySmart CFO — Local Dev Launcher
# Run this once from the project root:  .\run_local.ps1
# It starts the FastAPI backend AND the Vite frontend.

$root = $PSScriptRoot

Write-Host ""
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "  PaySmart CFO  —  Local Dev Stack" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "  Backend  : http://localhost:8000" -ForegroundColor Green
Write-Host "  Frontend : http://localhost:5173" -ForegroundColor Green
Write-Host "  API docs : http://localhost:8000/docs" -ForegroundColor Yellow
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host ""

# Start backend in a new PowerShell window
Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-Command",
  "Set-Location '$root'; Write-Host 'Starting FastAPI backend...' -ForegroundColor Green; python -m uvicorn server:app --reload --port 8000"
)

# Give backend a second to start
Start-Sleep -Seconds 2

# Start frontend in a new PowerShell window
Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-Command",
  "Set-Location '$root\frontend'; Write-Host 'Starting Vite frontend...' -ForegroundColor Green; node 'C:\Program Files\nodejs\node_modules\npm\bin\npm-cli.js' run dev"
)

Write-Host "Both servers started in separate windows." -ForegroundColor Green
Write-Host "Open http://localhost:5173 in your browser." -ForegroundColor Cyan
Write-Host ""
Write-Host "Press any key to open the browser now..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
Start-Process "http://localhost:5173"
