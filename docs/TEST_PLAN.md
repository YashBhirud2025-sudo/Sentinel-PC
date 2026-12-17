# Sentinel PC --- Test Plan (Release 1 MVP)

## 1. Test Layers

1. **Unit tests (`tests/unit/`)**
   - Centralized unit conversion helpers (`bytes_to_mib`, `bytes_to_gib`, rate formatting).
   - CPU/memory collector normalization, `cpu_freq=None`, and OS exceptions.
   - Disk capacity vs. disk I/O separation, `PermissionError` handling, counter resets, sleep/resume gaps.
   - Network rate calculations, first-sample warm-up (`unavailable`, never `0`), counter reset (`curr < prev`), and `dt <= 0` guards.
   - Process collector normalization by logical cores, `System Idle Process` tagging, empty names (`""` -> `<Protected / Unknown>`), `NoSuchProcess`, and `AccessDenied` accounting.
   - Settings persistence, invalid JSON recovery, and range clamping.
   - Log/path redaction utilities.

2. **Integration tests (`tests/integration/`)**
   - End-to-end `CollectionService` worker thread emitting `OverviewSnapshot` and `ProcessListSnapshot` signals, pause/resume, interval updates, and clean thread shutdown.

3. **UI tests (`tests/ui/`, via `pytest-qt`)**
   - Main window creation, displaying valid and `unavailable` / `permission_denied` states without crashing or showing `0` for unavailable sensors.
   - Process table search filtering and numeric/text sorting via `QSortFilterProxyModel`.
   - Pause/resume toggle and refresh interval controls.
   - Bounded chart ring-buffer capacity enforcement.

4. **Performance & reliability tests (`tests/performance/`)**
   - Process churn stress test (simulating 400+ changing processes over repeated ticks) verifying bounded memory and non-blocking sorting/filtering.
   - Live workstation overhead benchmark recorded in `docs/OVERHEAD_REPORT.md`.
