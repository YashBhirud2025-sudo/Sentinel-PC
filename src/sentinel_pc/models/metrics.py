"""Normalized metric models, snapshots, and centralized unit conversions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

BYTES_PER_KIB = 1024
BYTES_PER_MIB = 1024 * 1024
BYTES_PER_GIB = 1024 * 1024 * 1024
BYTES_PER_TIB = 1024 * 1024 * 1024 * 1024


class MetricStatus(StrEnum):
    """Explicit measurement availability state."""

    VALID = "valid"
    UNAVAILABLE = "unavailable"
    PERMISSION_DENIED = "permission_denied"
    ERROR = "error"


def bytes_to_kib(num_bytes: int | float) -> float:
    """Convert bytes to kibibytes (KiB)."""
    return float(num_bytes) / BYTES_PER_KIB


def bytes_to_mib(num_bytes: int | float) -> float:
    """Convert bytes to mebibytes (MiB)."""
    return float(num_bytes) / BYTES_PER_MIB


def bytes_to_gib(num_bytes: int | float) -> float:
    """Convert bytes to gibibytes (GiB)."""
    return float(num_bytes) / BYTES_PER_GIB


def format_bytes(num_bytes: int | float | None, unavailable_text: str = "Unavailable") -> str:
    """Format a byte count using binary IEC units."""
    if num_bytes is None:
        return unavailable_text
    value = float(num_bytes)
    if value < 0:
        return unavailable_text
    if value >= BYTES_PER_TIB:
        return f"{value / BYTES_PER_TIB:.2f} TiB"
    if value >= BYTES_PER_GIB:
        return f"{value / BYTES_PER_GIB:.2f} GiB"
    if value >= BYTES_PER_MIB:
        return f"{value / BYTES_PER_MIB:.1f} MiB"
    if value >= BYTES_PER_KIB:
        return f"{value / BYTES_PER_KIB:.1f} KiB"
    return f"{int(value)} B"


def format_rate_bytes_per_sec(
    rate_bps: float | None,
    unavailable_text: str = "Unavailable",
) -> str:
    """Format a throughput rate in bytes/sec using binary IEC units per second."""
    if rate_bps is None or rate_bps < 0:
        return unavailable_text
    if rate_bps >= BYTES_PER_GIB:
        return f"{rate_bps / BYTES_PER_GIB:.2f} GiB/s"
    if rate_bps >= BYTES_PER_MIB:
        return f"{rate_bps / BYTES_PER_MIB:.2f} MiB/s"
    if rate_bps >= BYTES_PER_KIB:
        return f"{rate_bps / BYTES_PER_KIB:.1f} KiB/s"
    return f"{rate_bps:.0f} B/s"


def format_percent(
    value: float | None,
    decimals: int = 1,
    unavailable_text: str = "Unavailable",
) -> str:
    """Format a percentage reading without substituting zero for None."""
    if value is None:
        return unavailable_text
    return f"{value:.{decimals}f}%"


def status_label(status: MetricStatus) -> str:
    """Return a user-friendly status label for non-valid metrics."""
    labels = {
        MetricStatus.VALID: "Valid",
        MetricStatus.UNAVAILABLE: "Unavailable",
        MetricStatus.PERMISSION_DENIED: "Permission denied",
        MetricStatus.ERROR: "Error",
    }
    return labels[status]


@dataclass(frozen=True, slots=True)
class MetricSample:
    """Normalized measurement with explicit source, unit, and availability status."""

    metric_id: str
    value: float | int | None
    unit: str
    timestamp_utc: datetime
    source: str
    status: MetricStatus
    details: str | None = None

    def __post_init__(self) -> None:
        if self.status != MetricStatus.VALID and self.value is not None:
            raise ValueError("Non-valid MetricSample must not carry a fabricated numeric value.")
        if self.status == MetricStatus.VALID and self.value is None:
            raise ValueError("Valid MetricSample must carry a numeric value.")

    @property
    def is_valid(self) -> bool:
        """Return True when the sample holds a trusted measurement."""
        return self.status == MetricStatus.VALID and self.value is not None

    @classmethod
    def valid(
        cls,
        metric_id: str,
        value: float | int,
        unit: str,
        timestamp_utc: datetime,
        source: str,
        details: str | None = None,
    ) -> MetricSample:
        """Create a valid metric sample."""
        return cls(
            metric_id=metric_id,
            value=value,
            unit=unit,
            timestamp_utc=timestamp_utc,
            source=source,
            status=MetricStatus.VALID,
            details=details,
        )

    @classmethod
    def unavailable(
        cls,
        metric_id: str,
        unit: str,
        timestamp_utc: datetime,
        source: str,
        status: MetricStatus = MetricStatus.UNAVAILABLE,
        details: str | None = None,
    ) -> MetricSample:
        """Create a non-valid sample without substituting zero."""
        if status == MetricStatus.VALID:
            raise ValueError("unavailable() cannot create a VALID sample.")
        return cls(
            metric_id=metric_id,
            value=None,
            unit=unit,
            timestamp_utc=timestamp_utc,
            source=source,
            status=status,
            details=details,
        )


def format_sample(sample: MetricSample) -> str:
    """Format a MetricSample cleanly for display."""
    if not sample.is_valid or sample.value is None:
        return status_label(sample.status)
    if sample.unit == "%":
        return format_percent(float(sample.value))
    if sample.unit == "bytes":
        return format_bytes(sample.value)
    if sample.unit == "B/s":
        return format_rate_bytes_per_sec(float(sample.value))
    if sample.unit == "MHz":
        return f"{float(sample.value):.0f} MHz"
    return f"{sample.value} {sample.unit}".strip()


@dataclass(frozen=True, slots=True)
class CpuSnapshot:
    """Immutable CPU telemetry snapshot."""

    utilization_total: MetricSample
    frequency_current: MetricSample
    logical_cores: MetricSample
    physical_cores: MetricSample
    timestamp_utc: datetime


@dataclass(frozen=True, slots=True)
class MemorySnapshot:
    """Immutable physical memory telemetry snapshot."""

    total: MetricSample
    available: MetricSample
    used: MetricSample
    utilization_percent: MetricSample
    timestamp_utc: datetime


@dataclass(frozen=True, slots=True)
class DiskVolumeSnapshot:
    """Immutable per-volume disk capacity reading."""

    device: str
    mountpoint: str
    fstype: str
    total: MetricSample
    used: MetricSample
    free: MetricSample
    used_percent: MetricSample


@dataclass(frozen=True, slots=True)
class DiskSnapshot:
    """Immutable disk snapshot keeping capacity separated from I/O rates."""

    volumes: tuple[DiskVolumeSnapshot, ...]
    read_bytes_per_sec: MetricSample
    write_bytes_per_sec: MetricSample
    timestamp_utc: datetime


@dataclass(frozen=True, slots=True)
class NetworkSnapshot:
    """Immutable aggregate network throughput snapshot."""

    upload_bytes_per_sec: MetricSample
    download_bytes_per_sec: MetricSample
    timestamp_utc: datetime


@dataclass(frozen=True, slots=True)
class ProcessEntry:
    """Normalized per-process resource record (read-only, data-minimized)."""

    pid: int
    name: str
    cpu_percent: float | None
    memory_rss_bytes: int | None
    memory_percent: float | None
    is_idle_process: bool = False
    name_unavailable: bool = False


@dataclass(frozen=True, slots=True)
class ProcessListSnapshot:
    """Immutable snapshot of enumerated processes and access coverage counts."""

    processes: tuple[ProcessEntry, ...]
    total_seen: int
    skipped_access_denied: int
    skipped_gone: int
    status: MetricStatus
    timestamp_utc: datetime
    details: str | None = None


@dataclass(frozen=True, slots=True)
class OverviewSnapshot:
    """Immutable bundle of all fast-cadence system overview metrics."""

    cpu: CpuSnapshot
    memory: MemorySnapshot
    disk: DiskSnapshot
    network: NetworkSnapshot
    self_rss_bytes: int | None
    self_cpu_percent: float | None
    timestamp_utc: datetime
