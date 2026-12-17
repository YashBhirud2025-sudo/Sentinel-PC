# Sentinel PC

**Understand. Monitor. Diagnose.**

Sentinel PC is a **local-first, read-only Windows desktop system monitor**
(Release 1 MVP). It collects focused CPU, memory, disk, network, and process
measurements under a standard (non-administrator) Windows user account, renders
bounded live charts, and exposes explicit availability states without
modifying system state.

---

## Core Guarantees (Release 1 MVP)

- **Read-only by default:** No process termination, service control, startup
  editing, registry changes, or "PC cleaning" actions.
- **Standard-user execution:** Runs without administrator elevation (`IsUserAnAdmin: False`).
- **Local-first & zero telemetry:** Initiates zero outbound network connections
  (`net_conns = 0`); settings and size-limited logs stay under
  `%LOCALAPPDATA%\SentinelPC\`.
- **Zero vs. Unavailable separation:** Missing, warming-up, or
  permission-denied metrics keep `value=None` and render explicit status badges
  instead of fabricating `0`.
- **Data minimization:** Process enumeration never requests command lines
  (`cmdline`), environment variables (`environ`), or file contents.
- **Non-blocking architecture:** OS polling runs on a dedicated `QThread`
  worker and delivers immutable snapshots to the PySide6 UI via queued signals.

---

## Requirements

- Windows 10 or Windows 11 (64-bit)
- Python 3.12+ (64-bit; validated on Python 3.14.6)

---

## Setup & Installation

Run from the repository root in PowerShell:

```powershell
.\scripts\dev_setup.ps1
```

Or manually:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.lock
pip install --no-deps -e .
```

For runtime-only installation using the locked runtime dependencies:

```powershell
pip install -r requirements.lock
pip install --no-deps -e .
```

---

## Running Sentinel PC

Launch the desktop application:

```powershell
.\.venv\Scripts\python.exe -m sentinel_pc.main
```

Or run the console validation probe (warm-up + live reading across CPU, RAM,
disk capacity, disk I/O, network rates, and top processes):

```powershell
.\.venv\Scripts\python.exe -m sentinel_pc.main --probe
```

---

## Building the Windows `.exe`

Install the pinned packaging dependencies and run the build script:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-packaging.lock
.\scripts\build_windows.ps1
```

This creates a standalone executable at `dist\SentinelPC.exe` and its SHA-256
checksum at `dist\SentinelPC.exe.sha256`.

---

## Development Checks

```powershell
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\ruff.exe format --check src tests
.\.venv\Scripts\mypy.exe src
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\pytest.exe -v
```

---

## Documentation

- [Engineering Plan](docs/Sentinel_PC_Engineering_Plan.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Data Dictionary](docs/DATA_DICTIONARY.md)
- [Compatibility & License Matrix](docs/COMPATIBILITY.md)
- [Security Threat Model](docs/SECURITY_THREAT_MODEL.md)
- [Test Plan](docs/TEST_PLAN.md)
- [Overhead Report](docs/OVERHEAD_REPORT.md)
- [ADR 0001: Local-First Read-Only Scope](docs/decisions/0001-local-first-read-only.md)
- [Security Policy](SECURITY.md)
- [Contributing Guide](CONTRIBUTING.md)

---

## Known MVP Limitations

- Release 1 MVP covers live system monitoring only; SQLite historical
  storage, rule-based diagnostic observations, report export, and optional
  GPU/temperature hardware integrations are scoped to Releases 2 and 3.
- Protected Windows kernel processes that deny access or return an empty image
  name under standard user rights are displayed as `<Protected / Unknown>` or
  counted transparently under `Restricted` processes.
- First-sample ticks for delta-based metrics (CPU%, disk I/O, network rates,
  and newly seen processes) report an explicit warm-up/unavailable state rather
  than estimating zero.
