$ErrorActionPreference = "Stop"

$RootDir = $PSScriptRoot
$VenvUvicorn = Join-Path $RootDir "venv\Scripts\uvicorn.exe"
$FrontendDir = Join-Path $RootDir "agent-ui"

if (-not (Test-Path $VenvUvicorn)) {
    Write-Host "[ERROR] Virtual environment not found at: $VenvUvicorn" -ForegroundColor Red
    Write-Host "Setup: python -m venv venv; .\venv\Scripts\pip install -r requirements.txt" -ForegroundColor Yellow
    Write-Host "Then run: .\start.ps1" -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[ERROR] Frontend dependencies not installed in: $FrontendDir" -ForegroundColor Red
    Write-Host "Setup: cd agent-ui; npm install; cd .." -ForegroundColor Yellow
    Write-Host "Then run: .\start.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host "Starting Backend (FastAPI) at http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Write-Host "Starting Frontend (Vite)   at http://localhost:5173 ..." -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop both servers.`n" -ForegroundColor DarkGray

$backend = Start-Process -FilePath $VenvUvicorn `
    -ArgumentList "main:app", "--reload", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $RootDir `
    -PassThru -NoNewWindow

$frontend = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $FrontendDir `
    -PassThru -NoNewWindow

try {
    while (-not $backend.HasExited -and -not $frontend.HasExited) {
        Start-Sleep -Milliseconds 500
    }
}
finally {
    Write-Host "`nStopping servers..." -ForegroundColor Yellow
    if ($backend -and -not $backend.HasExited) {
        & taskkill /PID $backend.Id /T /F 2>$null | Out-Null
    }
    if ($frontend -and -not $frontend.HasExited) {
        & taskkill /PID $frontend.Id /T /F 2>$null | Out-Null
    }
    Write-Host "Both servers stopped." -ForegroundColor Green
}
