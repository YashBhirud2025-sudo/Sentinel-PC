"""Performance and bounded-memory stress tests under process churn."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import pytest
from pytestqt.qtbot import QtBot

from sentinel_pc.models.metrics import (
    CpuSnapshot,
    DiskSnapshot,
    MemorySnapshot,
    MetricSample,
    MetricStatus,
    NetworkSnapshot,
    OverviewSnapshot,
    ProcessEntry,
    ProcessListSnapshot,
)
from sentinel_pc.ui.viewmodels.dashboard_vm import DashboardViewModel
from sentinel_pc.ui.widgets.process_table import ProcessTableWidget


def _sample_overview() -> OverviewSnapshot:
    now = datetime.now(UTC)
    return OverviewSnapshot(
        cpu=CpuSnapshot(
            utilization_total=MetricSample.valid("cpu.utilization_total", 20.0, "%", now, "mock"),
            frequency_current=MetricSample.valid(
                "cpu.frequency_current", 2500.0, "MHz", now, "mock"
            ),
            logical_cores=MetricSample.valid("cpu.logical_cores", 8, "count", now, "mock"),
            physical_cores=MetricSample.valid("cpu.physical_cores", 4, "count", now, "mock"),
            timestamp_utc=now,
        ),
        memory=MemorySnapshot(
            total=MetricSample.valid("memory.total", 16 * 1024**3, "bytes", now, "mock"),
            available=MetricSample.valid("memory.available", 8 * 1024**3, "bytes", now, "mock"),
            used=MetricSample.valid("memory.used", 8 * 1024**3, "bytes", now, "mock"),
            utilization_percent=MetricSample.valid(
                "memory.utilization_percent", 50.0, "%", now, "mock"
            ),
            timestamp_utc=now,
        ),
        disk=DiskSnapshot(
            volumes=(),
            read_bytes_per_sec=MetricSample.valid(
                "disk.io.read_bytes_per_sec", 1024.0, "B/s", now, "mock"
            ),
            write_bytes_per_sec=MetricSample.valid(
                "disk.io.write_bytes_per_sec", 2048.0, "B/s", now, "mock"
            ),
            timestamp_utc=now,
        ),
        network=NetworkSnapshot(
            upload_bytes_per_sec=MetricSample.valid(
                "network.io.upload_bytes_per_sec", 512.0, "B/s", now, "mock"
            ),
            download_bytes_per_sec=MetricSample.valid(
                "network.io.download_bytes_per_sec", 4096.0, "B/s", now, "mock"
            ),
            timestamp_utc=now,
        ),
        self_rss_bytes=None,
        self_cpu_percent=None,
        timestamp_utc=now,
    )


@pytest.mark.performance
def test_dashboard_viewmodel_enforces_bounded_ring_buffer() -> None:
    vm = DashboardViewModel(max_points=120)
    sample_snap = _sample_overview()

    for _ in range(5000):
        bundle = vm.push_overview(sample_snap)

    assert len(bundle.x_indices) == 120
    assert len(bundle.cpu_percent) == 120
    assert len(bundle.memory_percent) == 120
    assert len(bundle.disk_read_kib_s) == 120
    assert len(bundle.net_download_kib_s) == 120
    assert bundle.x_indices[-1] == 5000.0
    assert bundle.x_indices[0] == 4881.0


@pytest.mark.performance
def test_process_table_handles_high_churn_without_blocking(qtbot: QtBot) -> None:
    widget = ProcessTableWidget(show_idle_default=False)
    qtbot.addWidget(widget)

    now = datetime.now(UTC)
    t_start = time.perf_counter()
    for tick in range(50):
        entries = tuple(
            ProcessEntry(
                pid=1000 + i + (tick % 7),
                name=f"worker_{i % 40}.exe",
                cpu_percent=float((i * 3 + tick) % 100) / 2.0,
                memory_rss_bytes=(i + 1) * 512 * 1024,
                memory_percent=float(i % 50) * 0.2,
            )
            for i in range(500)
        )
        snap = ProcessListSnapshot(
            processes=entries,
            total_seen=500,
            skipped_access_denied=3,
            skipped_gone=2,
            status=MetricStatus.VALID,
            timestamp_utc=now,
        )
        widget.update_snapshot(snap)
        if tick == 25:
            widget.search_input.setText("worker_1")

    elapsed = time.perf_counter() - t_start
    assert widget.proxy_model.rowCount() > 0
    assert elapsed < 3.0
