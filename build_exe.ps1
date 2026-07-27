$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[1/5] Creating Python virtual environment..."
    try {
        py -3.12 -m venv .venv
    } catch {
        py -3.11 -m venv .venv
    }
}

Write-Host "[2/5] Activating environment..."
& .\.venv\Scripts\Activate.ps1

Write-Host "[3/5] Installing dependencies..."
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .

Write-Host "[4/5] Running tests..."
pytest

Write-Host "[5/5] Building onedir executable..."
pyinstaller --noconfirm --clean BeadPixelStudio.spec

Write-Host ""
Write-Host "Build complete: $PSScriptRoot\dist\BeadPixelStudio\BeadPixelStudio.exe"
