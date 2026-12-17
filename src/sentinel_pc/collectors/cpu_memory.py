"""CPU and physical memory collectors using psutil."""

from __future__ import annotations

from typing import Any

import psutil

from sentinel_pc.collectors.base import (
    PsutilBackend,
    UtcFn,
    map_os_exception_to_status,
    sanitize_error_details,
    utc_now,
)
from sentinel_pc.models.metrics import CpuSnapshot, MemorySnapshot, MetricSample, MetricStatus


class CpuMemoryCollector:
    """Collects normalized overall CPU and physical memory metrics."""

    def __init__(
        self,
        backend: PsutilBackend | Any = psutil,
        utc_fn: UtcFn = utc_now,
    ) -> None:
        self._backend = backend
        self._utc_fn = utc_fn
        self._cpu_warmed_up = False

    def reset_baseline(self) -> None:
        """Reset warm-up baseline so the next sample re-primes cleanly."""
        self._cpu_warmed_up = False

    def collect_cpu(self) -> CpuSnapshot:
        """Collect overall CPU utilization, frequency, and core counts."""
        now = self._utc_fn()

        try:
            raw_pct = float(self._backend.cpu_percent(interval=None))
            if not self._cpu_warmed_up:
                self._cpu_warmed_up = True
                utilization = MetricSample.unavailable(
                    metric_id="cpu.utilization_total",
                    unit="%",
                    timestamp_utc=now,
                    source="psutil.cpu_percent",
                    details="Warming up CPU baseline",
                )
            else:
                clamped = max(0.0, min(100.0, raw_pct))
                utilization = MetricSample.valid(
                    metric_id="cpu.utilization_total",
                    value=clamped,
                    unit="%",
                    timestamp_utc=now,
                    source="psutil.cpu_percent",
                )
        except Exception as exc:
            utilization = MetricSample.unavailable(
                metric_id="cpu.utilization_total",
                unit="%",
                timestamp_utc=now,
                source="psutil.cpu_percent",
                status=map_os_exception_to_status(exc),
                details=sanitize_error_details(exc),
            )

        freq_sample = self._collect_cpu_freq(now)
        logical_sample = self._collect_cpu_count(now, logical=True, metric_id="cpu.logical_cores")
        physical_sample = self._collect_cpu_count(
            now, logical=False, metric_id="cpu.physical_cores"
        )

        return CpuSnapshot(
            utilization_total=utilization,
            frequency_current=freq_sample,
            logical_cores=logical_sample,
            physical_cores=physical_sample,
            timestamp_utc=now,
        )

    def _collect_cpu_freq(self, now: Any) -> MetricSample:
        try:
            freq = self._backend.cpu_freq()
            if freq is None or getattr(freq, "current", None) is None:
                return MetricSample.unavailable(
                    metric_id="cpu.frequency_current",
                    unit="MHz",
                    timestamp_utc=now,
                    source="psutil.cpu_freq",
                    details="CPU frequency unavailable",
                )
            current = float(freq.current)
            if current <= 0:
                return MetricSample.unavailable(
                    metric_id="cpu.frequency_current",
                    unit="MHz",
                    timestamp_utc=now,
                    source="psutil.cpu_freq",
                    details="CPU frequency reported non-positive value",
                )
            max_mhz = float(getattr(freq, "max", 0.0) or 0.0)
            details = f"Max {max_mhz:.0f} MHz" if max_mhz > 0 else None
            return MetricSample.valid(
                metric_id="cpu.frequency_current",
                value=current,
                unit="MHz",
                timestamp_utc=now,
                source="psutil.cpu_freq",
                details=details,
            )
        except Exception as exc:
            return MetricSample.unavailable(
                metric_id="cpu.frequency_current",
                unit="MHz",
                timestamp_utc=now,
                source="psutil.cpu_freq",
                status=map_os_exception_to_status(exc),
                details=sanitize_error_details(exc),
            )

    def _collect_cpu_count(self, now: Any, *, logical: bool, metric_id: str) -> MetricSample:
        try:
            count = self._backend.cpu_count(logical=logical)
            if count is None or int(count) <= 0:
                return MetricSample.unavailable(
                    metric_id=metric_id,
                    unit="count",
                    timestamp_utc=now,
                    source="psutil.cpu_count",
                    details="Core count unavailable",
                )
            return MetricSample.valid(
                metric_id=metric_id,
                value=int(count),
                unit="count",
                timestamp_utc=now,
                source="psutil.cpu_count",
            )
        except Exception as exc:
            return MetricSample.unavailable(
                metric_id=metric_id,
                unit="count",
                timestamp_utc=now,
                source="psutil.cpu_count",
                status=map_os_exception_to_status(exc),
                details=sanitize_error_details(exc),
            )

    def collect_memory(self) -> MemorySnapshot:
        """Collect physical RAM totals, available bytes, used bytes, and percentage."""
        now = self._utc_fn()
        source = "psutil.virtual_memory"
        try:
            vm = self._backend.virtual_memory()
            total_val = int(vm.total)
            avail_val = int(vm.available)
            used_val = int(vm.used)
            pct_val = max(0.0, min(100.0, float(vm.percent)))

            if total_val <= 0:
                raise OSError("Reported non-positive total physical memory")

            return MemorySnapshot(
                total=MetricSample.valid("memory.total", total_val, "bytes", now, source),
                available=MetricSample.valid("memory.available", avail_val, "bytes", now, source),
                used=MetricSample.valid("memory.used", used_val, "bytes", now, source),
                utilization_percent=MetricSample.valid(
                    "memory.utilization_percent", pct_val, "%", now, source
                ),
                timestamp_utc=now,
            )
        except Exception as exc:
            status: MetricStatus = map_os_exception_to_status(exc)
            detail = sanitize_error_details(exc)
            return MemorySnapshot(
                total=MetricSample.unavailable(
                    "memory.total", "bytes", now, source, status, detail
                ),
                available=MetricSample.unavailable(
                    "memory.available", "bytes", now, source, status, detail
                ),
                used=MetricSample.unavailable("memory.used", "bytes", now, source, status, detail),
                utilization_percent=MetricSample.unavailable(
                    "memory.utilization_percent", "%", now, source, status, detail
                ),
                timestamp_utc=now,
            )
