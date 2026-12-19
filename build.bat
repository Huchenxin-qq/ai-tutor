@echo off
setlocal
cd /d "%~dp0"

echo [1/6] Checking Python 3.12...
python --version
python -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)"
if errorlevel 1 (
  echo [ERROR] Python 3.12 is required. Stop.
  exit /b 1
)

echo [2/6] Installing / upgrading PyInstaller...
python -m pip install --upgrade pyinstaller
if errorlevel 1 (
  echo [WARN] Normal pip install failed; retry with --break-system-packages ...
  python -m pip install --upgrade --break-system-packages pyinstaller
  if errorlevel 1 (
    echo [ERROR] Could not install PyInstaller.
    exit /b 1
  )
)

echo [3/6] Cleaning build\ dist\ and old spec...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist ai-tutor.spec del /q ai-tutor.spec

echo [4/6] Building ai-tutor.exe with PyInstaller...
python -m PyInstaller --noconfirm --clean --onefile --name ai-tutor ^
  --add-data "web;web" ^
  --add-data "skills;skills" ^
  --add-data "data\seed;data\seed" ^
  --add-data "data\taxonomy.json;data" ^
  --add-data "certs;certs" ^
  --add-data "memory\mem.exe;memory" ^
  --collect-submodules pypdf ^
  server.py
if errorlevel 1 (
  echo [ERROR] PyInstaller build failed.
  exit /b 1
)
rem If the workspace carries a low integrity label (sandbox), the onefile
rem bootloader cannot create its temp dir. Setting Medium is a no-op otherwise.
icacls "dist\ai-tutor.exe" /setintegritylevel Medium >nul 2>nul

echo [5/6] Creating dist\data ...
if not exist dist\data mkdir dist\data

echo [6/6] Done.
if not exist dist\ai-tutor.exe (
  echo [ERROR] dist\ai-tutor.exe not found.
  exit /b 1
)
echo   dist\ai-tutor.exe
echo   dist\data\   (empty; runtime files are created on first run)
echo.
echo Run:  dist\ai-tutor.exe   (opens http://127.0.0.1:8000)
echo Optional: put a .env next to the exe (LLM_BASE_URL / LLM_MODEL / LLM_API_KEY). Never commit it.
endlocal
