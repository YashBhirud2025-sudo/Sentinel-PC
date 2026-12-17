param(
    [switch]$SkipChecks
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$PyInstallerExe = Join-Path $RepoRoot ".venv\Scripts\pyinstaller.exe"

if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment not found. Run .\scripts\dev_setup.ps1 first."
}
if (-not (Test-Path $PyInstallerExe)) {
    throw "PyInstaller not installed in .venv. Install packaging dependencies first: pip install -r requirements-packaging.lock"
}

if (-not $SkipChecks) {
    Write-Host "Running Ruff, mypy, and pytest before packaging..."
    & (Join-Path $RepoRoot ".venv\Scripts\ruff.exe") check src tests
    if ($LASTEXITCODE -ne 0) { throw "Ruff check failed." }

    & (Join-Path $RepoRoot ".venv\Scripts\mypy.exe") src
    if ($LASTEXITCODE -ne 0) { throw "mypy check failed." }

    $prevPlatform = $env:QT_QPA_PLATFORM
    $env:QT_QPA_PLATFORM = "offscreen"
    try {
        & (Join-Path $RepoRoot ".venv\Scripts\pytest.exe") -q
        if ($LASTEXITCODE -ne 0) { throw "pytest failed." }
    } finally {
        $env:QT_QPA_PLATFORM = $prevPlatform
    }
}

Write-Host "Cleaning previous build and dist artifacts..."
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }

Write-Host "Building standalone Windows executable (dist\SentinelPC.exe)..."
& $PyInstallerExe --clean --noconfirm sentinel_pc.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

$ExePath = Join-Path $RepoRoot "dist\SentinelPC.exe"
if (-not (Test-Path $ExePath)) {
    throw "Expected output executable not found: $ExePath"
}

$Hash = (Get-FileHash -Algorithm SHA256 $ExePath).Hash.ToLowerInvariant()
$HashFile = "$ExePath.sha256"
"$Hash *SentinelPC.exe" | Set-Content -Path $HashFile -Encoding utf8

$SizeMiB = [math]::Round((Get-Item $ExePath).Length / 1MB, 2)
Write-Host "Build complete:"
Write-Host "  Executable: $ExePath ($SizeMiB MiB)"
Write-Host "  SHA-256:    $Hash"
Write-Host "  Hash file:  $HashFile"
