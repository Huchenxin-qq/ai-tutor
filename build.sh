#!/usr/bin/env bash
# Build a single-file executable for ai-tutor on macOS / Linux.
# Usage:  ./build.sh
# Optional: PYTHON=python3.12 ./build.sh
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  PY="python"
fi

echo "[1/6] Checking Python 3.12..."
"$PY" --version
if ! "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)'; then
  echo "[ERROR] Python 3.12 is required. Stop." >&2
  exit 1
fi

echo "[2/6] Installing / upgrading PyInstaller..."
if ! "$PY" -m pip install --upgrade pyinstaller; then
  echo "[WARN] Normal pip install failed; retry with --break-system-packages ..."
  "$PY" -m pip install --upgrade --break-system-packages pyinstaller
fi

echo "[3/6] Cleaning build/ dist/ and old spec..."
rm -rf build dist ai-tutor.spec

echo "[4/6] Building ai-tutor with PyInstaller..."
"$PY" -m PyInstaller --noconfirm --clean --onefile --name ai-tutor \
  --add-data "web:web" \
  --add-data "skills:skills" \
  --add-data "data/seed:data/seed" \
  --add-data "data/taxonomy.json:data" \
  --add-data "certs:certs" \
  --collect-submodules pypdf \
  server.py

echo "[5/6] Creating dist/data ..."
mkdir -p dist/data

echo "[6/6] Done."
if [ ! -f dist/ai-tutor ]; then
  echo "[ERROR] dist/ai-tutor not found." >&2
  exit 1
fi
echo "  dist/ai-tutor"
echo "  dist/data/   (empty; runtime files are created on first run)"
echo
echo "Run:  ./dist/ai-tutor   (opens http://127.0.0.1:8000)"
echo "Optional: put a .env next to the executable (LLM_BASE_URL / LLM_MODEL / LLM_API_KEY). Never commit it."
