"""CLI and GUI entry point for Sentinel PC."""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Sequence

from sentinel_pc import APP_NAME, __version__
from sentinel_pc.collectors import (
    CpuMemoryCollector,
    DiskCollector,
    NetworkCollector,
    ProcessCollector,
)
from sentinel_pc.models.metrics import format_bytes, format_percent, format_sample


def run_console_probe(delay_seconds: float = 1.0) -> int:
    """Print two consecutive console snapshots to validate live collectors without GUI."""
    cpu_mem = CpuMemoryCollector()
    disk = DiskCollector()
    net = NetworkCollector()
    procs = ProcessCollector()

    # Warm-up pass
    cpu_mem.collect_cpu()
    mem = cpu_mem.collect_memory()
    disk.collect()
    net.collect()
    procs.collect(
        total_memory_bytes=int(mem.total.value) if mem.total.is_valid and mem.total.value else None
    )

    time.sleep(max(0.1, delay_seconds))

    cpu = cpu_mem.collect_cpu()
    mem = cpu_mem.collect_memory()
    disk_snap = disk.collect()
    net_snap = net.collect()
    proc_snap = procs.collect(
        total_memory_bytes=int(mem.total.value) if mem.total.is_valid and mem.total.value else None
    )

    print(f"{APP_NAME} v{__version__} — Console Probe")
    print(
        f"CPU: {format_sample(cpu.utilization_total)} "
        f"({format_sample(cpu.frequency_current)}, "
        f"{cpu.physical_cores.value or '?'}C/{cpu.logical_cores.value or '?'}T)"
    )
    print(
        f"RAM: {format_sample(mem.utilization_percent)} "
        f"({format_bytes(mem.used.value)} / {format_bytes(mem.total.value)}, "
        f"{format_bytes(mem.available.value)} free)"
    )
    print(
        f"Disk I/O: Read {format_sample(disk_snap.read_bytes_per_sec)} | "
        f"Write {format_sample(disk_snap.write_bytes_per_sec)}"
    )
    for vol in disk_snap.volumes:
        print(
            f"  Volume {vol.mountpoint} ({vol.fstype}): "
            f"{format_bytes(vol.used.value)} / {format_bytes(vol.total.value)} "
            f"({format_sample(vol.used_percent)})"
        )
    print(
        f"Network: Up {format_sample(net_snap.upload_bytes_per_sec)} | "
        f"Down {format_sample(net_snap.download_bytes_per_sec)}"
    )

    active_procs = [p for p in proc_snap.processes if not p.is_idle_process]
    top_cpu = sorted(active_procs, key=lambda p: p.cpu_percent or -1.0, reverse=True)[:5]
    print(
        f"Processes: {len(proc_snap.processes)} enumerated "
        f"(restricted={proc_snap.skipped_access_denied}, exited={proc_snap.skipped_gone})"
    )
    for entry in top_cpu:
        print(
            f"  PID {entry.pid:>6}  {entry.name:<28}  "
            f"CPU {format_percent(entry.cpu_percent, unavailable_text='—'):>7}  "
            f"RAM {format_bytes(entry.memory_rss_bytes, unavailable_text='—'):>10}"
        )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments and launch Sentinel PC GUI or console validation probe."""
    parser = argparse.ArgumentParser(prog="sentinel-pc", description=f"{APP_NAME} monitor")
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Run a one-shot console collector probe (warm-up + sample) and exit.",
    )
    parser.add_argument(
        "--probe-delay",
        type=float,
        default=1.0,
        help="Warm-up interval in seconds for --probe mode (default: 1.0).",
    )
    args, remaining = parser.parse_known_args(list(argv) if argv is not None else None)

    if args.probe:
        return run_console_probe(delay_seconds=args.probe_delay)

    from sentinel_pc.app import run_gui

    return run_gui([sys.argv[0], *remaining])


if __name__ == "__main__":
    raise SystemExit(main())
