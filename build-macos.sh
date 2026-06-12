#!/usr/bin/env bash
set -euo pipefail

# Build macOS .app bundle. Run on macOS only.
# Output: backend/dist/PangdunXiaoxiaole.app and dist-macos/PangdunXiaoxiaole-macOS.zip

ROOT="$(cd "$(dirname "$0")" && pwd)"
FRONTEND="$ROOT/frontend"
BACKEND="$ROOT/backend"
DIST_EMBED="$BACKEND/frontend_dist"
OUT_DIR="$ROOT/dist-macos"
APP_NAME="PangdunXiaoxiaole"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This script must run on macOS." >&2
  exit 1
fi

echo "==> [1/6] Install frontend deps"
cd "$FRONTEND"
npm ci || npm install

echo "==> [2/6] Build frontend"
npm run build

echo "==> [3/6] Copy frontend dist"
rm -rf "$DIST_EMBED"
cp -R "$FRONTEND/dist" "$DIST_EMBED"

echo "==> [4/6] Install Python deps"
cd "$BACKEND"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
# pywebview on macOS uses Cocoa/WebKit through pyobjc.
python -m pip install "pyobjc>=10.0"

echo "==> [5/6] Build .app with PyInstaller"
rm -rf build dist
pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "$APP_NAME" \
  --add-data "frontend_dist:frontend_dist" \
  main.py

echo "==> [6/6] Zip .app artifact"
mkdir -p "$OUT_DIR"
rm -f "$OUT_DIR/$APP_NAME-macOS.zip"
ditto -c -k --sequesterRsrc --keepParent "$BACKEND/dist/$APP_NAME.app" "$OUT_DIR/$APP_NAME-macOS.zip"

echo "Done: $OUT_DIR/$APP_NAME-macOS.zip"
