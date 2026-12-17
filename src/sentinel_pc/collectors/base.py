"""Shared collector helpers, monotonic timing, and delta-rate calculation."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from sentinel_pc.models.metrics import MetricSample, MetricStatus
from sentinel_pc.security.redaction import redact_text

MAX_COUNTER_DELTA_GAP_SECONDS = 30.0


class PsutilBackend(Protocol):
    """Minimal subset of psutil used by Sentinel PC MVP collectors."""

    NoSuchProcess: type[BaseException]
    AccessDenied: type[BaseException]
    ZombieProcess: type[BaseException]

    def cpu_percent(self, interval: float | None = None) -> float: ...

    def cpu_freq(self) -> Any: ...

    def cpu_count(self, logical: bool = True) -> int | None: ...

    def virtual_memory(self) -> Any: ...

    def disk_partitions(self, all: bool = False) -> list[Any]: ...

    def disk_usage(self, path: str) -> Any: ...

    def disk_io_counters(self) -> Any: ...

    def net_io_counters(self) -> Any: ...

    def process_iter(self, attrs: list[str] | None = None) -> Iterable[Any]: ...


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def monotonic_now() -> float:
    """Return monotonic clock seconds for safe interval deltas."""
    return time.monotonic()


def sanitize_error_details(exc: BaseException) -> str:
    """Return a concise, redacted summary of a collector exception."""
    detail = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
    return redact_text(detail)


def compute_counter_rate(
    prev_value: int | None,
    prev_mono: float | None,
    curr_value: int,
    curr_mono: float,
    *,
    metric_id: str,
    source: str,
    timestamp_utc: datetime,
    max_gap_seconds: float = MAX_COUNTER_DELTA_GAP_SECONDS,
) -> MetricSample:
    """Calculate a byte-per-second rate from cumulative monotonic counter readings."""
    if prev_value is None or prev_mono is None:
        return MetricSample.unavailable(
            metric_id=metric_id,
            unit="B/s",
            timestamp_utc=timestamp_utc,
            source=source,
            details="Warming up counter baseline",
        )

    dt = curr_mono - prev_mono
    if dt <= 0:
        return MetricSample.unavailable(
            metric_id=metric_id,
            unit="B/s",
            timestamp_utc=timestamp_utc,
            source=source,
            details="Non-positive monotonic interval",
        )

    if dt > max_gap_seconds:
        return MetricSample.unavailable(
            metric_id=metric_id,
            unit="B/s",
            timestamp_utc=timestamp_utc,
            source=source,
            details="Counter baseline reset after sleep or long pause",
        )

    if curr_value < prev_value:
        return MetricSample.unavailable(
            metric_id=metric_id,
            unit="B/s",
            timestamp_utc=timestamp_utc,
            source=source,
            details="OS counter reset or wrapped",
        )

    rate = (curr_value - prev_value) / dt
    return MetricSample.valid(
        metric_id=metric_id,
        value=rate,
        unit="B/s",
        timestamp_utc=timestamp_utc,
        source=source,
    )


@dataclass(slots=True)
class DualCounterState:
    """Tracks previous counter pairs and monotonic timestamps across polls."""

    prev_first: int | None = None
    prev_second: int | None = None
    prev_mono: float | None = None

    def reset(self) -> None:
        """Clear saved baselines after unavailability or error."""
        self.prev_first = None
        self.prev_second = None
        self.prev_mono = None

    def compute_pair(
        self,
        curr_first: int,
        curr_second: int,
        curr_mono: float,
        *,
        first_metric_id: str,
        second_metric_id: str,
        source: str,
        timestamp_utc: datetime,
        max_gap_seconds: float = MAX_COUNTER_DELTA_GAP_SECONDS,
    ) -> tuple[MetricSample, MetricSample]:
        """Compute two rate samples and update the stored baseline."""
        sample_a = compute_counter_rate(
            self.prev_first,
            self.prev_mono,
            curr_first,
            curr_mono,
            metric_id=first_metric_id,
            source=source,
            timestamp_utc=timestamp_utc,
            max_gap_seconds=max_gap_seconds,
        )
        sample_b = compute_counter_rate(
            self.prev_second,
            self.prev_mono,
            curr_second,
            curr_mono,
            metric_id=second_metric_id,
            source=source,
            timestamp_utc=timestamp_utc,
            max_gap_seconds=max_gap_seconds,
        )
        self.prev_first = curr_first
        self.prev_second = curr_second
        self.prev_mono = curr_mono
        return sample_a, sample_b


def map_os_exception_to_status(exc: BaseException) -> MetricStatus:
    """Map an operating-system exception to an explicit MetricStatus."""
    if isinstance(exc, PermissionError):
        return MetricStatus.PERMISSION_DENIED
    if isinstance(exc, (OSError, NotImplementedError)):
        return MetricStatus.UNAVAILABLE
    return MetricStatus.ERROR


ClockFn = Callable[[], float]
UtcFn = Callable[[], datetime]
