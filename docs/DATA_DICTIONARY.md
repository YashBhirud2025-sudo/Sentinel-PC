# Sentinel PC --- Data Dictionary (Release 1 MVP)

Every metric collected by Sentinel PC uses the normalized `MetricSample`
contract:

- `metric_id`: Stable identifier documented below.
- `value`: Numeric reading (`float` or `int`), or `None` when not valid.
- `unit`: Explicit unit (`%`, `bytes`, `B/s`, `MHz`, `count`).
- `timestamp_utc`: UTC timestamp when the sample was recorded.
- `source`: Underlying measurement provider (e.g., `psutil.cpu_percent`).
- `status`: `valid | unavailable | permission_denied | error`.
- `details`: Optional sanitized explanation (no command lines or secrets).

> **Zero vs. Unavailable invariant:** Sentinel PC never substitutes `0` for
> an unavailable, warming-up, or permission-denied measurement. `0` means an
> actual measured reading of zero; non-valid states carry `value = None`.

---

## 1. CPU metrics

| `metric_id` | Source API | Unit | Sampling Method & Windows Semantics | Failure / Unavailable States |
|---|---|---|---|---|
| `cpu.utilization_total` | `psutil.cpu_percent(interval=None)` | `%` | Non-blocking delta over OS CPU kernel times since previous call. First warm-up sample returns `unavailable` until baseline interval elapses. | `unavailable` during warm-up or `dt <= 0`; `error` on unexpected OS failure. |
| `cpu.frequency_current` | `psutil.cpu_freq()` | `MHz` | Snapshot current CPU clock reported by Windows WMI/power interface. Note: `min` may be reported as `0.0` on Windows and is not treated as an error. | `unavailable` if `cpu_freq()` returns `None` or raises `NotImplementedError`/`OSError` (common in VMs). |
| `cpu.logical_cores` | `psutil.cpu_count(logical=True)` | `count` | Logical processors (including SMT/hyperthreading threads). | `unavailable` if API returns `None`. |
| `cpu.physical_cores` | `psutil.cpu_count(logical=False)` | `count` | Physical CPU cores. | `unavailable` if API returns `None`. |

---

## 2. Memory metrics

| `metric_id` | Source API | Unit | Sampling Method & Windows Semantics | Failure / Unavailable States |
|---|---|---|---|---|
| `memory.total` | `psutil.virtual_memory().total` | `bytes` | Total physical RAM installed and usable by Windows. | `error` on OS API exception. |
| `memory.available` | `psutil.virtual_memory().available` | `bytes` | Physical memory immediately available without swapping (`free` matches `available` in `psutil` on Windows). | `error` on OS API exception. |
| `memory.used` | `psutil.virtual_memory().used` | `bytes` | On Windows `psutil`, calculated as `total - available`. | `error` on OS API exception. |
| `memory.utilization_percent` | `psutil.virtual_memory().percent` | `%` | `(total - available) / total * 100` rounded to 1 decimal place. | `error` on OS API exception. |

---

## 3. Disk capacity metrics (separated from Disk I/O)

| `metric_id` | Source API | Unit | Sampling Method & Windows Semantics | Failure / Unavailable States |
|---|---|---|---|---|
| `disk.volume.total` | `psutil.disk_partitions(all=False)` + `psutil.disk_usage(mountpoint).total` | `bytes` | Per mounted fixed volume capacity. Skips empty-fstype unmounted/optical entries safely. | `permission_denied` on `PermissionError`; `unavailable` on `OSError` (e.g., locked/disconnected drive). |
| `disk.volume.used` | `psutil.disk_usage(mountpoint).used` | `bytes` | Bytes used on the volume. | Same as above. |
| `disk.volume.free` | `psutil.disk_usage(mountpoint).free` | `bytes` | Bytes free on the volume. | Same as above. |
| `disk.volume.used_percent` | `psutil.disk_usage(mountpoint).percent` | `%` | Percentage of volume capacity used. | Same as above. |

---

## 4. Disk I/O throughput metrics

| `metric_id` | Source API | Unit | Sampling Method & Windows Semantics | Failure / Unavailable States |
|---|---|---|---|---|
| `disk.io.read_bytes_per_sec` | `psutil.disk_io_counters()` (`read_bytes`) | `B/s` | `(curr.read_bytes - prev.read_bytes) / monotonic_dt`. | `unavailable` on first warm-up sample, counter reset (`curr < prev`), `dt <= 0`, sleep/resume jump (`dt > max_gap`), or `disk_io_counters()` returning `None` (e.g. `diskperf -n`). |
| `disk.io.write_bytes_per_sec` | `psutil.disk_io_counters()` (`write_bytes`) | `B/s` | `(curr.write_bytes - prev.write_bytes) / monotonic_dt`. | Same as above. |

---

## 5. Network throughput metrics

| `metric_id` | Source API | Unit | Sampling Method & Windows Semantics | Failure / Unavailable States |
|---|---|---|---|---|
| `network.io.upload_bytes_per_sec` | `psutil.net_io_counters()` (`bytes_sent`) | `B/s` | Aggregate `(curr.bytes_sent - prev.bytes_sent) / monotonic_dt` across active NICs. | `unavailable` on first warm-up sample, counter reset (`curr < prev`), `dt <= 0`, sleep/resume jump, or no NIC counters. |
| `network.io.download_bytes_per_sec` | `psutil.net_io_counters()` (`bytes_recv`) | `B/s` | Aggregate `(curr.bytes_recv - prev.bytes_recv) / monotonic_dt` across active NICs. | Same as above. |

---

## 6. Process list metrics

Collected via a single-pass `psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"])` without requesting `cmdline`, `environ`, `open_files`, `connections`, or `status` (data minimization and low-overhead collection; see `COMPATIBILITY.md`).

| Field | Source API | Unit | Sampling Method & Windows Semantics | Failure / Unavailable States |
|---|---|---|---|---|
| `pid` | `proc.info["pid"]` | `int` | OS process identifier. | Skipped (`skipped_gone`) if `NoSuchProcess`. |
| `name` | `proc.info["name"]` | `str` | Process executable name. Protected Windows processes may return `""`; displayed as `<Protected / Unknown>`. | `AccessDenied` increments `skipped_access_denied`. |
| `cpu_percent` | `proc.info["cpu_percent"] / logical_cores` | `%` | Normalized to `0.0–100.0%` of total logical CPU capacity (matching Windows Task Manager). First-seen PIDs or `System Idle Process` (PID 0) are tagged explicitly (`is_idle_process=True`). | `None` if unreadable / warming up. |
| `memory_rss_bytes` | `proc.info["memory_info"].rss` | `bytes` | Working set (RSS) memory in bytes. | `None` if inaccessible. |
| `memory_percent` | `rss / total_memory_bytes * 100` | `%` | Computed from `memory_rss_bytes` and the snapshot's total physical RAM (`0.0–100.0%`). | `None` if RSS or total RAM is unavailable. |
