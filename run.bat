@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo [1/3] Creating virtual environment...
  py -3.12 -m venv .venv
  if errorlevel 1 py -3.11 -m venv .venv
)
call .venv\Scripts\activate.bat
if errorlevel 1 exit /b 1
echo [2/3] Installing/updating dependencies...
python -m pip install --upgrade pip
pip install -e .
if errorlevel 1 exit /b 1
echo [3/3] Starting BeadPixel Studio...
python -m beadpixel
endlocal
