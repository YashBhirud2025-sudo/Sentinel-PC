"""Total network upload/download throughput collector."""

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
from sentinel_pc.models.metrics import MetricSample, NetworkSnapshot


class NetworkCollector:
    """Computes aggregate upload and download byte rates from counter deltas."""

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
        self._net_state = DualCounterState()

    def reset_baseline(self) -> None:
        """Clear saved network counter baselines."""
        self._net_state.reset()

    def collect(self) -> NetworkSnapshot:
        """Collect aggregate upload and download rates in bytes/second."""
        now = self._utc_fn()
        source = "psutil.net_io_counters"
        try:
            counters = self._backend.net_io_counters()
            curr_mono = self._clock_fn()
            if counters is None:
                self._net_state.reset()
                return NetworkSnapshot(
                    upload_bytes_per_sec=MetricSample.unavailable(
                        "network.io.upload_bytes_per_sec",
                        "B/s",
                        now,
                        source,
                        details="Network counters unavailable",
                    ),
                    download_bytes_per_sec=MetricSample.unavailable(
                        "network.io.download_bytes_per_sec",
                        "B/s",
                        now,
                        source,
                        details="Network counters unavailable",
                    ),
                    timestamp_utc=now,
                )

            upload, download = self._net_state.compute_pair(
                int(counters.bytes_sent),
                int(counters.bytes_recv),
                curr_mono,
                first_metric_id="network.io.upload_bytes_per_sec",
                second_metric_id="network.io.download_bytes_per_sec",
                source=source,
                timestamp_utc=now,
                max_gap_seconds=self._max_gap_seconds,
            )
            return NetworkSnapshot(
                upload_bytes_per_sec=upload,
                download_bytes_per_sec=download,
                timestamp_utc=now,
            )
        except Exception as exc:
            self._net_state.reset()
            status = map_os_exception_to_status(exc)
            detail = sanitize_error_details(exc)
            return NetworkSnapshot(
                upload_bytes_per_sec=MetricSample.unavailable(
                    "network.io.upload_bytes_per_sec", "B/s", now, source, status, detail
                ),
                download_bytes_per_sec=MetricSample.unavailable(
                    "network.io.download_bytes_per_sec", "B/s", now, source, status, detail
                ),
                timestamp_utc=now,
            )
