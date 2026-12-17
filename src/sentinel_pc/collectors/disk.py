"""Disk capacity and disk I/O rate collector (kept strictly separated)."""

from __future__ import annotations

from typing import Any

import psutil

from sentinel_pc.collectors.base import (
    MAX_COUNTER_DELTA_GAP_SECONDS,
    ClockFn,
    DualCounterState,
    PsutilBackend,
    UtcFn,
    map_os_exception_to_status,
    monotonic_now,
    sanitize_error_details,
    utc_now,
)
from sentinel_pc.models.metrics import DiskSnapshot, DiskVolumeSnapshot, MetricSample, MetricStatus


def _should_skip_partition(partition: Any) -> bool:
    opts = str(getattr(partition, "opts", "")).lower()
    fstype = str(getattr(partition, "fstype", "")).strip()
    if "cdrom" in opts and not fstype:
        return True
    return not fstype


class DiskCollector:
    """Collects per-volume capacity and cumulative-delta disk I/O rates."""

    def __init__(
        self,
        backend: PsutilBackend | Any = psutil,
        clock_fn: ClockFn = monotonic_now,
        utc_fn: UtcFn = utc_now,
        max_gap_seconds: float = MAX_COUNTER_DELTA_GAP_SECONDS,
    ) -> None:
        self._backend = backend
        self._clock_fn = clock_fn
        self._utc_fn = utc_fn
        self._max_gap_seconds = max_gap_seconds
        self._io_state = DualCounterState()

    def reset_baseline(self) -> None:
        """Clear saved I/O counter baselines."""
        self._io_state.reset()

    def collect(self) -> DiskSnapshot:
        """Collect mounted volume capacity and read/write byte rates."""
        now = self._utc_fn()
        volumes = self._collect_volumes(now)
        read_sample, write_sample = self._collect_io_rates(now)
        return DiskSnapshot(
            volumes=volumes,
            read_bytes_per_sec=read_sample,
            write_bytes_per_sec=write_sample,
            timestamp_utc=now,
        )

    def _collect_volumes(self, now: Any) -> tuple[DiskVolumeSnapshot, ...]:
        source = "psutil.disk_usage"
        try:
            partitions = self._backend.disk_partitions(all=False)
        except Exception:
            return ()

        snapshots: list[DiskVolumeSnapshot] = []
        for part in partitions:
            if _should_skip_partition(part):
                continue
            device = str(getattr(part, "device", ""))
            mountpoint = str(getattr(part, "mountpoint", ""))
            fstype = str(getattr(part, "fstype", ""))
            try:
                usage = self._backend.disk_usage(mountpoint)
                snapshots.append(
                    DiskVolumeSnapshot(
                        device=device,
                        mountpoint=mountpoint,
                        fstype=fstype,
                        total=MetricSample.valid(
                            "disk.volume.total", int(usage.total), "bytes", now, source
                        ),
                        used=MetricSample.valid(
                            "disk.volume.used", int(usage.used), "bytes", now, source
                        ),
                        free=MetricSample.valid(
                            "disk.volume.free", int(usage.free), "bytes", now, source
                        ),
                        used_percent=MetricSample.valid(
                            "disk.volume.used_percent",
                            max(0.0, min(100.0, float(usage.percent))),
                            "%",
                            now,
                            source,
                        ),
                    )
                )
            except Exception as exc:
                status: MetricStatus = map_os_exception_to_status(exc)
                detail = sanitize_error_details(exc)
                snapshots.append(
                    DiskVolumeSnapshot(
                        device=device,
                        mountpoint=mountpoint,
                        fstype=fstype,
                        total=MetricSample.unavailable(
                            "disk.volume.total", "bytes", now, source, status, detail
                        ),
                        used=MetricSample.unavailable(
                            "disk.volume.used", "bytes", now, source, status, detail
                        ),
                        free=MetricSample.unavailable(
                            "disk.volume.free", "bytes", now, source, status, detail
                        ),
                        used_percent=MetricSample.unavailable(
                            "disk.volume.used_percent", "%", now, source, status, detail
                        ),
                    )
                )
        return tuple(snapshots)

    def _collect_io_rates(self, now: Any) -> tuple[MetricSample, MetricSample]:
        source = "psutil.disk_io_counters"
        try:
            counters = self._backend.disk_io_counters()
            curr_mono = self._clock_fn()
            if counters is None:
                self._io_state.reset()
                return (
                    MetricSample.unavailable(
                        "disk.io.read_bytes_per_sec",
                        "B/s",
                        now,
                        source,
                        details="Disk I/O counters unavailable",
                    ),
                    MetricSample.unavailable(
                        "disk.io.write_bytes_per_sec",
                        "B/s",
                        now,
                        source,
                        details="Disk I/O counters unavailable",
                    ),
                )

            return self._io_state.compute_pair(
                int(counters.read_bytes),
                int(counters.write_bytes),
                curr_mono,
                first_metric_id="disk.io.read_bytes_per_sec",
                second_metric_id="disk.io.write_bytes_per_sec",
                source=source,
                timestamp_utc=now,
                max_gap_seconds=self._max_gap_seconds,
            )
        except Exception as exc:
            self._io_state.reset()
            status = map_os_exception_to_status(exc)
            detail = sanitize_error_details(exc)
            return (
                MetricSample.unavailable(
                    "disk.io.read_bytes_per_sec", "B/s", now, source, status, detail
                ),
                MetricSample.unavailable(
                    "disk.io.write_bytes_per_sec", "B/s", now, source, status, detail
                ),
            )
