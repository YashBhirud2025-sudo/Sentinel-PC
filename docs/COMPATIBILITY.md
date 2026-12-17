# Sentinel PC --- Compatibility & Dependency Matrix (Release 1 MVP)

## 1. Supported Operating Systems & Runtime

- **Target OS:** Windows 10 (64-bit) and Windows 11 (64-bit).
- **Privilege level:** Standard (non-administrator) Windows user account.
- **Python:** Python 3.12+ (64-bit). Tested on Python 3.14.6 (MSC v.1944 64-bit).
- **Non-Windows platforms:** Not supported in Release 1; core data models and
  unit tests using mocked collectors remain portable for CI validation.

## 2. Reference Hardware Matrix

| Environment | OS Build | CPU | RAM | GPU(s) | Notes |
|---|---|---|---|---|---|
| Reference dev laptop | Windows 11 Home Single Language 10.0.26300 (64-bit) | AMD Ryzen 7 170 (8 cores / 16 logical processors) | 16 GiB (15.32 GiB usable) | AMD Radeon(TM) Graphics + NVIDIA GeForce RTX 3050 Laptop GPU | Standard user (`yash-s-tuf\yash`). GPU telemetry deferred to Release 3. |
| Systems without dedicated GPU | Windows 10/11 64-bit | Any x64 CPU | >= 4 GiB | Integrated or basic display adapter | Fully supported; MVP does not depend on vendor GPU APIs. |

## 3. Verified MVP Behavior & Known Windows Limitations

- **Protected / kernel processes:** Under a standard user account, some OS
  processes return `AccessDenied` or an empty `name` string (observed locally
  on PID `236`). Sentinel PC labels empty-name accessible entries as
  `<Protected / Unknown>` and tracks inaccessible processes explicitly via
  `skipped_access_denied` / `skipped_gone` counters.
- **CPU frequency:** On Windows, `psutil.cpu_freq()` can report `min=0.0`
  (observed locally: `current=1978.0, min=0.0, max=3201.0`) or return `None` in
  virtualized environments. Sentinel PC uses only `current` (and `max` if
  positive) and treats `None` as `unavailable`.
- **Disk counters:** Systems with `diskperf -n` or certain virtual storage
  drivers may return `None` for `psutil.disk_io_counters()`; Disk I/O cards
  display `Unavailable` while Disk Capacity continues working independently.
- **Process collection latency:** Benchmarking 353 processes on the reference
  laptop showed `psutil.process_iter(['pid', 'name', 'cpu_percent',
  'memory_info'])` completes in ~1.76 s, whereas querying `proc.status()`
  increased latency to ~6.66 s. MVP process collection omits `proc.status()`
  and computes `memory_percent` from `rss / total_memory * 100` to keep CPU
  overhead low, and runs process collection on a separate 3 s cadence from the
  1 s overview metrics.

## 4. Dependency & License Review (MVP)

| Package | Version | License | Purpose | Notes |
|---|---|---|---|---|
| `PySide6` (`PySide6_Essentials`, `PySide6_Addons`, `shiboken6`) | `6.12.1` | LGPLv3 / GPLv2 / Commercial | Desktop Qt 6 UI | Used dynamically via standard PyPI wheels; no source modifications. |
| `psutil` | `7.2.2` | BSD-3-Clause | Cross-platform process and system telemetry | Core read-only collector backend. |
| `pyqtgraph` | `0.14.0` | MIT | Real-time bounded time-series charts | Uses `numpy` for array buffers. |
| `numpy` | `2.5.1` | BSD-3-Clause | Numeric buffers for `pyqtgraph` | Installed as `pyqtgraph` dependency. |
| `pytest` (dev) | `9.2.0` | MIT | Test runner | Development/CI only. |
| `pytest-qt` (dev) | `4.5.0` | MIT | Qt signal and widget testing | Development/CI only. |
| `ruff` (dev) | `0.17.7` | MIT | Linting and formatting | Development/CI only. |
| `mypy` (dev) | `2.5.0` | MIT | Static type checking | Development/CI only. |

Optional Release 3 dependencies (`nvidia-ml-py`, `LibreHardwareMonitor`) are
explicitly excluded from MVP pending Release 2 and Release 3 license/packaging
gates.
