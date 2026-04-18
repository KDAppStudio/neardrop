@echo off
setlocal
cd /d "%~dp0"

echo.
echo ============================================================
echo   NearDrop -- Windows Build Script
echo ============================================================
echo.

:: ── Step 1: Install dependencies ────────────────────────────────────────────
echo [1/4] Installing dependencies...
pip install --quiet PyQt6 "qrcode[pil]" Pillow pyinstaller
if errorlevel 1 (
    echo ERROR: pip install failed. Make sure Python is installed.
    pause & exit /b 1
)
echo       Done.
echo.

:: ── Step 2: Generate icon ────────────────────────────────────────────────────
echo [2/4] Generating app icon...
python create_icon.py
if errorlevel 1 (
    echo ERROR: Icon generation failed.
    pause & exit /b 1
)
echo       Done.
echo.

:: ── Step 3: Clean previous build ─────────────────────────────────────────────
echo [3/4] Cleaning previous build...
if exist "dist\NearDrop.exe" del /f /q "dist\NearDrop.exe"
if exist "build" rmdir /s /q "build"
echo       Done.
echo.

:: ── Step 4: Build exe ─────────────────────────────────────────────────────────
echo [4/4] Building NearDrop.exe with PyInstaller...
pyinstaller ^
    --onefile ^
    --windowed ^
    --name NearDrop ^
    --icon neardrop.ico ^
    --add-data "server.py;." ^
    main.py

if errorlevel 1 (
    echo.
    echo ERROR: PyInstaller build failed.
    pause & exit /b 1
)

echo.
echo ============================================================
echo   Build complete!
echo   Output: dist\NearDrop.exe
echo ============================================================
echo.
pause
