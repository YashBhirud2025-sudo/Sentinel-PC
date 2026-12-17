# Sentinel PC --- Architecture (Release 1 MVP)

## 1. High-Level Data Flow

```text
Windows OS / psutil
        |
        v
Data Collector Layer (sentinel_pc.collectors)
  - CpuMemoryCollector
  - DiskCollector (capacity separated from I/O)
  - NetworkCollector
  - ProcessCollector
        |
        v
Normalized Immutable Models (sentinel_pc.models.metrics)
  - MetricSample (value, unit, timestamp_utc, source, status, details)
  - SystemSnapshot / OverviewSnapshot / ProcessListSnapshot
        |
        v
Background Collection Service (sentinel_pc.services.collection_service)
  - Dedicated QThread + QTimer cadence control
  - Separate overview cadence (default 1.0 s) and process cadence (default 3.0 s)
  - Emits snapshots via Qt signals (thread-safe queued connections)
        |
        v
ViewModel & Bounded Buffers (sentinel_pc.ui.viewmodels)
  - Fixed-size ring buffers (collections.deque(maxlen=N))
  - Unit formatting and unavailable-state mapping
        |
        v
PySide6 Main Window & Widgets (sentinel_pc.ui)
  - Overview cards, PyQtGraph bounded charts, disk capacity list, searchable/sortable QTableView
```

## 2. Core Architectural Rules

1. **Non-blocking UI:** Widgets never call `psutil` or Windows APIs directly.
   All polling happens inside `CollectionWorker` on a dedicated `QThread`.
2. **Immutable Snapshot Boundary:** Collectors emit frozen dataclasses
   (`OverviewSnapshot`, `ProcessListSnapshot`, `SystemSnapshot`) so the UI
   thread never races with background mutations.
3. **Explicit Availability:** Every metric uses `MetricStatus`. Unavailable,
   warming-up, permission-denied, or errored readings keep `value=None` and
   render explicit badges rather than `0`.
4. **Monotonic Interval Timing:** Disk I/O and network byte rates use
   `time.monotonic()` deltas, detecting counter resets (`curr < prev`) and
   abnormally large sleep/resume intervals.
5. **Bounded Memory:** Chart history uses fixed-size `deque(maxlen=...)` ring
   buffers; process views reuse `QAbstractTableModel` + `QSortFilterProxyModel`
   in place rather than leaking widgets or item objects.
6. **Separation of Concerns:** Unit conversions live exclusively in
   `sentinel_pc.models.metrics`. Redaction lives in `sentinel_pc.security.redaction`.
   Settings persistence lives in `sentinel_pc.config.settings`.
