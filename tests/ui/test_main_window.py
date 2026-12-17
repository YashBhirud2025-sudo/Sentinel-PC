"""PySide6 / pytest-qt UI tests for MainWindow, cards, charts, and process table."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot
from tests.conftest import FakePsutilBackend

from sentinel_pc.collectors import (
    CpuMemoryCollector,
    DiskCollector,
    NetworkCollector,
    ProcessCollector,
)
from sentinel_pc.config.defaults import (
    LOW_OVERHEAD_OVERVIEW_INTERVAL_MS,
    LOW_OVERHEAD_PROCESS_INTERVAL_MS,
)
from sentinel_pc.config.settings import AppSettings
from sentinel_pc.models.metrics import (
    CpuSnapshot,
    DiskSnapshot,
    DiskVolumeSnapshot,
    MemorySnapshot,
    MetricSample,
    MetricStatus,
    NetworkSnapshot,
    OverviewSnapshot,
    ProcessEntry,
    ProcessListSnapshot,
)
from sentinel_pc.services.collection_service import CollectionService, CollectionWorker
from sentinel_pc.ui.windows.main_window import MainWindow


def _make_overview(valid: bool = True) -> OverviewSnapshot:
    now = datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)
    if valid:
        cpu_util = MetricSample.valid("cpu.utilization_total", 33.5, "%", now, "psutil")
        freq = MetricSample.valid("cpu.frequency_current", 2800.0, "MHz", now, "psutil")
        read_s = MetricSample.valid("disk.io.read_bytes_per_sec", 2048.0, "B/s", now, "psutil")
        write_s = MetricSample.valid("disk.io.write_bytes_per_sec", 4096.0, "B/s", now, "psutil")
        up_s = MetricSample.valid("network.io.upload_bytes_per_sec", 1024.0, "B/s", now, "psutil")
        down_s = MetricSample.valid(
            "network.io.download_bytes_per_sec", 8192.0, "B/s", now, "psutil"
        )
    else:
        cpu_util = MetricSample.unavailable(
            "cpu.utilization_total", "%", now, "psutil", details="Warming up CPU baseline"
        )
        freq = MetricSample.unavailable("cpu.frequency_current", "MHz", now, "psutil")
        read_s = MetricSample.unavailable(
            "disk.io.read_bytes_per_sec",
            "B/s",
            now,
            "psutil",
            status=MetricStatus.PERMISSION_DENIED,
        )
        write_s = MetricSample.unavailable(
            "disk.io.write_bytes_per_sec",
            "B/s",
            now,
            "psutil",
            status=MetricStatus.PERMISSION_DENIED,
        )
        up_s = MetricSample.unavailable("network.io.upload_bytes_per_sec", "B/s", now, "psutil")
        down_s = MetricSample.unavailable("network.io.download_bytes_per_sec", "B/s", now, "psutil")

    cpu = CpuSnapshot(
        utilization_total=cpu_util,
        frequency_current=freq,
        logical_cores=MetricSample.valid("cpu.logical_cores", 8, "count", now, "psutil"),
        physical_cores=MetricSample.valid("cpu.physical_cores", 4, "count", now, "psutil"),
        timestamp_utc=now,
    )
    mem = MemorySnapshot(
        total=MetricSample.valid("memory.total", 16 * 1024**3, "bytes", now, "psutil"),
        available=MetricSample.valid("memory.available", 8 * 1024**3, "bytes", now, "psutil"),
        used=MetricSample.valid("memory.used", 8 * 1024**3, "bytes", now, "psutil"),
        utilization_percent=MetricSample.valid(
            "memory.utilization_percent", 50.0, "%", now, "psutil"
        ),
        timestamp_utc=now,
    )
    vol = DiskVolumeSnapshot(
        device="C:\\",
        mountpoint="C:\\",
        fstype="NTFS",
        total=MetricSample.valid("disk.volume.total", 500 * 1024**3, "bytes", now, "psutil"),
        used=MetricSample.valid("disk.volume.used", 250 * 1024**3, "bytes", now, "psutil"),
        free=MetricSample.valid("disk.volume.free", 250 * 1024**3, "bytes", now, "psutil"),
        used_percent=MetricSample.valid("disk.volume.used_percent", 50.0, "%", now, "psutil"),
    )
    disk = DiskSnapshot(
        volumes=(vol,),
        read_bytes_per_sec=read_s,
        write_bytes_per_sec=write_s,
        timestamp_utc=now,
    )
    net = NetworkSnapshot(
        upload_bytes_per_sec=up_s,
        download_bytes_per_sec=down_s,
        timestamp_utc=now,
    )
    return OverviewSnapshot(
        cpu=cpu,
        memory=mem,
        disk=disk,
        network=net,
        self_rss_bytes=42 * 1024**2,
        self_cpu_percent=0.5,
        timestamp_utc=now,
    )


def _create_window(
    qtbot: QtBot, warning: str | None = None
) -> tuple[MainWindow, CollectionService]:
    backend = FakePsutilBackend()
    worker = CollectionWorker(
        cpu_memory=CpuMemoryCollector(backend=backend),
        disk=DiskCollector(backend=backend),
        network=NetworkCollector(backend=backend),
        processes=ProcessCollector(backend=backend),
        measure_self=False,
    )
    service = CollectionService(worker=worker)
    win = MainWindow(
        settings=AppSettings(),
        collection_service=service,
        startup_warning=warning,
        persist_settings=False,
    )
    qtbot.addWidget(win)
    return win, service


@pytest.mark.ui
def test_dashboard_renders_valid_and_unavailable_states_without_zero_fabrication(
    qtbot: QtBot,
) -> None:
    win, service = _create_window(qtbot, warning="Recovered test warning")
    try:
        assert win._warning_banner.isHidden() is False

        win.on_overview_snapshot(_make_overview(valid=False))
        assert win.cpu_card.value_label.text() == "Unavailable"
        assert "0.0%" not in win.cpu_card.value_label.text()
        assert win.disk_io_card.value_label.text() == "Permission denied"
        assert win.network_card.value_label.text() == "Unavailable"

        win.on_overview_snapshot(_make_overview(valid=True))
        assert win.cpu_card.value_label.text() == "33.5%"
        assert win.memory_card.value_label.text() == "50.0%"
        assert "KiB/s" in win.disk_io_card.value_label.text()
        assert "KiB/s" in win.network_card.value_label.text()
    finally:
        service.stop()


@pytest.mark.ui
def test_process_table_search_idle_toggle_and_numeric_sort(qtbot: QtBot) -> None:
    win, service = _create_window(qtbot)
    try:
        now = datetime.now(UTC)
        snap = ProcessListSnapshot(
            processes=(
                ProcessEntry(0, "System Idle Process", 85.0, None, None, is_idle_process=True),
                ProcessEntry(10, "alpha.exe", 5.0, 200 * 1024**2, 1.2),
                ProcessEntry(20, "beta.exe", 42.0, 50 * 1024**2, 0.3),
                ProcessEntry(30, "gamma.exe", 9.0, 900 * 1024**2, 5.5),
                ProcessEntry(40, "delta.exe", None, 10 * 1024**2, 0.1),
            ),
            total_seen=6,
            skipped_access_denied=1,
            skipped_gone=0,
            status=MetricStatus.VALID,
            timestamp_utc=now,
        )
        win.on_process_snapshot(snap)

        proxy = win.process_table.proxy_model
        # Idle hidden by default -> 4 rows visible; sorted descending by CPU% (beta first).
        assert proxy.rowCount() == 4
        assert proxy.data(proxy.index(0, 1)) == "beta.exe"
        # None CPU% sorts last when descending
        assert proxy.data(proxy.index(3, 1)) == "delta.exe"

        # Toggle idle process visible
        win.process_table.show_idle_checkbox.setChecked(True)
        assert proxy.rowCount() == 5
        assert proxy.data(proxy.index(0, 1)) == "System Idle Process"

        # Search filter by name and PID
        win.process_table.search_input.setText("gamma")
        assert proxy.rowCount() == 1
        assert proxy.data(proxy.index(0, 0)) == "30"

        win.process_table.search_input.setText("20")
        assert proxy.rowCount() == 1
        assert proxy.data(proxy.index(0, 1)) == "beta.exe"
    finally:
        service.stop()


@pytest.mark.ui
def test_pause_resume_and_low_overhead_controls(qtbot: QtBot) -> None:
    win, service = _create_window(qtbot)
    try:
        service.start()
        with qtbot.waitSignal(service.paused_changed, timeout=2000):
            qtbot.mouseClick(win.pause_button, Qt.MouseButton.LeftButton)
        assert win.live_badge.text() == "Paused"
        assert win.pause_button.text() == "Resume"

        with qtbot.waitSignal(service.paused_changed, timeout=2000):
            qtbot.mouseClick(win.pause_button, Qt.MouseButton.LeftButton)
        assert win.live_badge.text() == "Live"

        win.low_overhead_checkbox.setChecked(True)
        assert win.overview_combo.isEnabled() is False
        assert win.process_combo.isEnabled() is False
        assert win._settings.overview_interval_ms == LOW_OVERHEAD_OVERVIEW_INTERVAL_MS
        assert win._settings.process_interval_ms == LOW_OVERHEAD_PROCESS_INTERVAL_MS
    finally:
        win.close()
        assert service.is_running() is False
