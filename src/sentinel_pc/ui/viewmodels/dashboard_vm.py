"""ViewModel maintaining bounded chart history buffers and metric display helpers."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

from sentinel_pc.config.defaults import DEFAULT_CHART_POINTS, MAX_CHART_POINTS, MIN_CHART_POINTS
from sentinel_pc.models.metrics import MetricSample, OverviewSnapshot, bytes_to_kib


def _sample_float_or_nan(sample: MetricSample, divisor: float = 1.0) -> float:
    if not sample.is_valid or sample.value is None:
        return math.nan
    return float(sample.value) / divisor


@dataclass(frozen=True, slots=True)
class ChartSeriesBundle:
    """Immutable copy of bounded chart arrays ready for PyQtGraph plotting."""

    x_indices: tuple[float, ...]
    cpu_percent: tuple[float, ...]
    memory_percent: tuple[float, ...]
    disk_read_kib_s: tuple[float, ...]
    disk_write_kib_s: tuple[float, ...]
    net_upload_kib_s: tuple[float, ...]
    net_download_kib_s: tuple[float, ...]


class DashboardViewModel:
    """Holds bounded ring buffers for live charts and tracks latest snapshots."""

    def __init__(self, max_points: int = DEFAULT_CHART_POINTS) -> None:
        self._max_points = max(MIN_CHART_POINTS, min(MAX_CHART_POINTS, max_points))
        self._sample_seq = 0
        self._x_indices: deque[float] = deque(maxlen=self._max_points)
        self._cpu_percent: deque[float] = deque(maxlen=self._max_points)
        self._memory_percent: deque[float] = deque(maxlen=self._max_points)
        self._disk_read_kib_s: deque[float] = deque(maxlen=self._max_points)
        self._disk_write_kib_s: deque[float] = deque(maxlen=self._max_points)
        self._net_upload_kib_s: deque[float] = deque(maxlen=self._max_points)
        self._net_download_kib_s: deque[float] = deque(maxlen=self._max_points)
        self.latest_overview: OverviewSnapshot | None = None

    @property
    def max_points(self) -> int:
        """Maximum number of samples retained in memory for live charts."""
        return self._max_points

    def set_max_points(self, max_points: int) -> None:
        """Resize bounded ring buffers while retaining the most recent samples."""
        clamped = max(MIN_CHART_POINTS, min(MAX_CHART_POINTS, max_points))
        if clamped == self._max_points:
            return
        self._max_points = clamped
        self._x_indices = deque(self._x_indices, maxlen=clamped)
        self._cpu_percent = deque(self._cpu_percent, maxlen=clamped)
        self._memory_percent = deque(self._memory_percent, maxlen=clamped)
        self._disk_read_kib_s = deque(self._disk_read_kib_s, maxlen=clamped)
        self._disk_write_kib_s = deque(self._disk_write_kib_s, maxlen=clamped)
        self._net_upload_kib_s = deque(self._net_upload_kib_s, maxlen=clamped)
        self._net_download_kib_s = deque(self._net_download_kib_s, maxlen=clamped)

    def push_overview(self, snapshot: OverviewSnapshot) -> ChartSeriesBundle:
        """Append an overview snapshot to the bounded chart history buffers."""
        self.latest_overview = snapshot
        self._sample_seq += 1

        self._x_indices.append(float(self._sample_seq))
        self._cpu_percent.append(_sample_float_or_nan(snapshot.cpu.utilization_total))
        self._memory_percent.append(_sample_float_or_nan(snapshot.memory.utilization_percent))
        self._disk_read_kib_s.append(
            bytes_to_kib(snapshot.disk.read_bytes_per_sec.value)
            if snapshot.disk.read_bytes_per_sec.is_valid
            and snapshot.disk.read_bytes_per_sec.value is not None
            else math.nan
        )
        self._disk_write_kib_s.append(
            bytes_to_kib(snapshot.disk.write_bytes_per_sec.value)
            if snapshot.disk.write_bytes_per_sec.is_valid
            and snapshot.disk.write_bytes_per_sec.value is not None
            else math.nan
        )
        self._net_upload_kib_s.append(
            bytes_to_kib(snapshot.network.upload_bytes_per_sec.value)
            if snapshot.network.upload_bytes_per_sec.is_valid
            and snapshot.network.upload_bytes_per_sec.value is not None
            else math.nan
        )
        self._net_download_kib_s.append(
            bytes_to_kib(snapshot.network.download_bytes_per_sec.value)
            if snapshot.network.download_bytes_per_sec.is_valid
            and snapshot.network.download_bytes_per_sec.value is not None
            else math.nan
        )
        return self.series_bundle()

    def series_bundle(self) -> ChartSeriesBundle:
        """Return an immutable snapshot of all bounded chart buffers."""
        return ChartSeriesBundle(
            x_indices=tuple(self._x_indices),
            cpu_percent=tuple(self._cpu_percent),
            memory_percent=tuple(self._memory_percent),
            disk_read_kib_s=tuple(self._disk_read_kib_s),
            disk_write_kib_s=tuple(self._disk_write_kib_s),
            net_upload_kib_s=tuple(self._net_upload_kib_s),
            net_download_kib_s=tuple(self._net_download_kib_s),
        )

    def clear(self) -> None:
        """Clear chart history while keeping capacity bounds intact."""
        self._sample_seq = 0
        self._x_indices.clear()
        self._cpu_percent.clear()
        self._memory_percent.clear()
        self._disk_read_kib_s.clear()
        self._disk_write_kib_s.clear()
        self._net_upload_kib_s.clear()
        self._net_download_kib_s.clear()
