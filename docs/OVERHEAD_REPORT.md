# Sentinel PC --- Overhead & Verification Report (Release 1 MVP)

## 1. Test Environment

- **OS:** Windows 11 Home Single Language 10.0.26300 (64-bit)
- **Processor:** AMD Ryzen 7 170 (8 cores / 16 logical processors)
- **Physical RAM:** 16 GiB (15.32 GiB usable)
- **Python:** 3.14.6 (64-bit)
- **Account privilege:** Standard user (`IsUserAnAdmin: False`)

## 2. Per-Collector Latency Micro-Benchmark

Measured directly against 353 live Windows processes via `psutil 7.2.2`:

| Operation | Measured Time | Design Impact |
|---|---|---|
| `psutil.cpu_percent(interval=None)` | `1.6 ms` | Included in 1 s overview cadence |
| `psutil.virtual_memory()` | `0.8 ms` | Included in 1 s overview cadence |
| `psutil.disk_partitions()` + `disk_io_counters()` | `3.0 ms` | Included in 1 s overview cadence |
| `psutil.net_io_counters()` | `25.8 ms` | Included in 1 s overview cadence |
| `psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info'])` | `1763.8 ms` | Placed on separate 3 s (default) / 5 s (low-overhead) cadence |
| `psutil.process_iter(..., 'status')` (rejected) | `6658.8 ms` | `status` omitted from MVP to save ~4.9 s per scan |

## 3. Live GUI Application Measurements

Measured with the real PySide6 `MainWindow` and `CollectionService` running on
Windows 11 against live OS counters:

| Mode | Window Duration | Overview Ticks | Process Ticks | Normalized CPU % | Process RSS | Network Sockets |
|---|---|---|---|---|---|---|
| Default (`1s / 3s`) | `11.15 s` | `7` | `3` | `3.94%` | `164.3 MiB` | `0` |
| Low-Overhead (`2s / 5s`) | `11.91 s` | `5` | `2` | `2.77%` | `164.4 MiB` | `0` |

### Observations & Known Limitations

- The ~164 MiB RSS reflects the PySide6 + PyQtGraph + NumPy runtime footprint
  and remained flat across both runs (`164.3 MiB` -> `164.4 MiB`), with chart
  history strictly bounded via `collections.deque(maxlen=120)`.
- CPU usage is dominated by periodic Windows `psutil.process_iter` scans over
  ~350 processes; enabling **Low-Overhead Mode** (`2s / 5s`) reduced CPU load
  from `3.94%` to `2.77%`.
- Confirmed `net_conns=0` and `IsUserAnAdmin: False`.
