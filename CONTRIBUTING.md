# Contributing to Sentinel PC

Thank you for helping keep Sentinel PC accurate, lightweight, and trustworthy.

## Development Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\scripts\dev_setup.ps1
```

Or manually:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
```

## Verification Commands

```powershell
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\ruff.exe format --check src tests
.\.venv\Scripts\mypy.exe src
.\.venv\Scripts\pytest.exe
```

## Engineering Rules

1. **Read-only MVP:** Never add process termination, service modification,
   registry editing, or automatic "optimization" actions.
2. **Never fabricate metrics:** Missing, warming-up, or permission-denied
   values must use `MetricStatus` (`unavailable`, `permission_denied`, `error`)
   with `value=None`, never `0`.
3. **Privacy & least privilege:** Never collect `cmdline`, `environ`, file
   contents, or secrets. Test changes as a standard (non-admin) Windows user.
4. **Thread separation:** All OS polling runs in worker threads; Qt widgets
   only consume immutable snapshots on the main UI thread.
5. **Centralized conversions:** Place unit conversions in `sentinel_pc.models.metrics`.
