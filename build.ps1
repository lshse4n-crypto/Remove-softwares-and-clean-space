# Build script: compile frontend -> package single-file exe via PyInstaller.
# Usage: run  ./build.ps1  in the project root (PowerShell).
# NOTE: kept ASCII-only on purpose so Windows PowerShell 5.1 (GBK locale)
#       never mis-decodes the file. The app window title is Chinese in main.py.
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$frontend = Join-Path $root "frontend"
$backend = Join-Path $root "backend"
$distEmbed = Join-Path $backend "frontend_dist"

# --- Python venv first: trim logo / sync logoPixel.ts / PyInstaller need Pillow ---
Write-Host "==> [0/5] Backend venv + pip" -ForegroundColor Cyan
Push-Location $backend
if (-not (Test-Path (Join-Path $backend ".venv"))) {
    python -m venv .venv
}
$py = Join-Path $backend ".venv\Scripts\python.exe"
$pyi = Join-Path $backend ".venv\Scripts\pyinstaller.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements.txt

$logoPng = Join-Path $backend "app-logo.png"
$icon = Join-Path $backend "app.ico"
$trimScript = Join-Path $backend "trim_logo.py"
if (Test-Path $logoPng) {
    Write-Host "==> [0b] Trim logo + sync logoPixel.ts" -ForegroundColor Cyan
    & $py $trimScript
    if (Test-Path $icon) { Remove-Item $icon -Force }
    Write-Host "==> [0c] Generating app.ico" -ForegroundColor Cyan
    & $py -c "from PIL import Image; Image.open(r'$logoPng').convert('RGBA').save(r'$icon', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
}
Pop-Location

Write-Host "==> [1/5] Install frontend deps" -ForegroundColor Cyan
Push-Location $frontend
if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    npm install
}
Write-Host "==> [2/5] Build frontend (vite build)" -ForegroundColor Cyan
npm run build
Pop-Location

Write-Host "==> [3/5] Copy frontend dist into backend\frontend_dist" -ForegroundColor Cyan
if (Test-Path $distEmbed) { Remove-Item $distEmbed -Recurse -Force }
Copy-Item (Join-Path $frontend "dist") $distEmbed -Recurse

Write-Host "==> [4/5] PyInstaller packaging" -ForegroundColor Cyan
Push-Location $backend

$pyArgs = @(
    "--noconfirm", "--clean", "--onefile", "--noconsole", "--uac-admin",
    "--name", "AnimalStrongPunch",
    "--manifest", (Join-Path $backend "app.manifest"),
    "--add-data", "frontend_dist;frontend_dist",
    "--collect-all", "webview"
)
if (Test-Path $icon) { $pyArgs += @("--icon", $icon) }
$pyArgs += "main.py"

& $pyi @pyArgs
Pop-Location

Write-Host "Done! exe at: $backend\dist\AnimalStrongPunch.exe (rename to Chinese name if you like)" -ForegroundColor Green
