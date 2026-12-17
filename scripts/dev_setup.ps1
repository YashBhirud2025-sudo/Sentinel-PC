$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creating Python virtual environment (.venv)..."
    python -m venv .venv
}

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"

Write-Host "Upgrading pip..."
& $VenvPython -m pip install --upgrade pip

Write-Host "Installing pinned development and runtime dependencies..."
& $VenvPython -m pip install -r requirements-dev.lock

Write-Host "Installing sentinel-pc in editable mode..."
& $VenvPython -m pip install --no-deps -e .

Write-Host "Setup complete. Activate with: .\.venv\Scripts\Activate.ps1"
