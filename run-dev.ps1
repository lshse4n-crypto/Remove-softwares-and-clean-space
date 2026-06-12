# Dev mode: run Vite (5273) + pywebview (loads 5273) together.
# Usage: ./run-dev.ps1  (run `npm install` in frontend and install backend
#        requirements first). ASCII-only to avoid PS 5.1 encoding issues.
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$frontend = Join-Path $root "frontend"
$backend = Join-Path $root "backend"

Write-Host "Starting Vite dev server..." -ForegroundColor Cyan
$vite = Start-Process -PassThru -WorkingDirectory $frontend -FilePath "npm" -ArgumentList "run", "dev"

Start-Sleep -Seconds 3
Write-Host "Starting pywebview (AISP_DEV=1)..." -ForegroundColor Cyan
$env:AISP_DEV = "1"
Push-Location $backend
python main.py
Pop-Location

if ($vite -and -not $vite.HasExited) { Stop-Process -Id $vite.Id -Force }
