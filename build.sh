#!/bin/bash
# Build script for 试题工作台 desktop app
# Usage: ./build.sh
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
echo "📁 Root: $ROOT"

# ── Step 1: Build frontend ──────────────────────────────────────────────────
echo ""
echo "🎨 Step 1: Building frontend..."
cd "$ROOT/frontend"
npm run build
echo "✅ Frontend built → frontend/dist/"

# ── Step 2: Copy frontend dist into backend for bundling ────────────────────
echo ""
echo "📦 Step 2: Preparing frontend for backend bundle..."
rm -rf "$ROOT/backend/frontend_dist"
cp -r "$ROOT/frontend/dist" "$ROOT/backend/frontend_dist"
echo "✅ Frontend copied → backend/frontend_dist/"

# ── Step 3: PyInstaller — bundle backend ────────────────────────────────────
echo ""
echo "🐍 Step 3: Building backend with PyInstaller..."
cd "$ROOT/backend"
source .venv/bin/activate

# Install PyInstaller if needed
pip show pyinstaller > /dev/null 2>&1 || pip install pyinstaller

pyinstaller workbench.spec --clean --noconfirm
echo "✅ Backend built → backend/dist/workbench-backend/"

# ── Step 4: Copy Pandoc binary ──────────────────────────────────────────────
echo ""
echo "📎 Step 4: Bundling Pandoc..."
PANDOC_SRC="$(readlink -f "$(which pandoc)")"
PANDOC_DEST="$ROOT/backend/dist/workbench-backend/pandoc"
mkdir -p "$PANDOC_DEST"
cp "$PANDOC_SRC" "$PANDOC_DEST/pandoc"
chmod +x "$PANDOC_DEST/pandoc"
echo "✅ Pandoc copied ($PANDOC_SRC → $PANDOC_DEST/pandoc)"

# ── Step 5: Electron Builder ───────────────────────────────────────────────
echo ""
echo "🔨 Step 5: Building Electron app..."
cd "$ROOT"
npx electron-builder --mac --config
echo ""
echo "🎉 Build complete! Check dist/ for the .dmg file."
