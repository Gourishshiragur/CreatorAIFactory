# Creator AI Factory — Start Backend + Frontend (Windows PowerShell)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Python = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
  Write-Host "ERROR: Virtual environment not found at $Python" -ForegroundColor Red
  exit 1
}

$existing = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
if ($existing) {
  Write-Host "Stopping older backend process(es) listening on port 8000: $($existing -join ', ')" -ForegroundColor Yellow
  foreach ($pidNum in $existing) {
    Stop-Process -Id $pidNum -Force -ErrorAction SilentlyContinue
  }
  Start-Sleep -Seconds 1
}

Write-Host "Starting CAIF Backend (FastAPI + Persistent SQLite WAL Scheduler) on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $Python -ArgumentList "-m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000" -PassThru -NoNewWindow

Start-Sleep -Seconds 2
Write-Host "Starting CAIF Frontend (React + Vite) on http://127.0.0.1:5173 ..." -ForegroundColor Green
$existingUi = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($existingUi) {
  Write-Host "Frontend is already running on http://127.0.0.1:5173 — opening browser..." -ForegroundColor Cyan
  Start-Process "http://127.0.0.1:5173/"
  Wait-Process -Id $backendProc.Id
  exit 0
}

try {
  Start-Job -ScriptBlock {
    Start-Sleep -Seconds 3
    Start-Process "http://127.0.0.1:5173/"
  } | Out-Null
  npm --prefix frontend run dev
} finally {
  if ($backendProc -and -not $backendProc.HasExited) {
    Stop-Process -Id $backendProc.Id -Force
  }
}
