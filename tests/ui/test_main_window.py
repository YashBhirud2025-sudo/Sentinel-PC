"""PySide6 / pytest-qt UI tests for MainWindow, cards, charts, and process table."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel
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


def _make_overview(
    valid: bool = True,
    *,
    cpu_pct: float = 33.5,
    memory_pct: float = 50.0,
    disk_used_pct: float = 50.0,
) -> OverviewSnapshot:
    now = datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)
    if valid:
        cpu_util = MetricSample.valid("cpu.utilization_total", cpu_pct, "%", now, "psutil")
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
    mem_total = 16 * 1024**3
    mem_used = int(mem_total * (memory_pct / 100.0))
    mem = MemorySnapshot(
        total=MetricSample.valid("memory.total", mem_total, "bytes", now, "psutil"),
        available=MetricSample.valid(
            "memory.available", mem_total - mem_used, "bytes", now, "psutil"
        ),
        used=MetricSample.valid("memory.used", mem_used, "bytes", now, "psutil"),
        utilization_percent=MetricSample.valid(
            "memory.utilization_percent", memory_pct, "%", now, "psutil"
        ),
        timestamp_utc=now,
    )
    disk_total = 500 * 1024**3
    disk_used = int(disk_total * (disk_used_pct / 100.0))
    vol = DiskVolumeSnapshot(
        device="C:\\",
        mountpoint="C:\\",
        fstype="NTFS",
        total=MetricSample.valid("disk.volume.total", disk_total, "bytes", now, "psutil"),
        used=MetricSample.valid("disk.volume.used", disk_used, "bytes", now, "psutil"),
        free=MetricSample.valid("disk.volume.free", disk_total - disk_used, "bytes", now, "psutil"),
        used_percent=MetricSample.valid(
            "disk.volume.used_percent", disk_used_pct, "%", now, "psutil"
        ),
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
def test_dashboard_uses_plain_language_and_moves_advanced_controls_to_settings(
    qtbot: QtBot,
) -> None:
    win, service = _create_window(qtbot)
    try:
        win.on_overview_snapshot(_make_overview(valid=True))
        assert win.health_title_label.text() == "Everything looks normal"
        assert "Read " in win.disk_io_card.value_label.text()
        assert "Write " in win.disk_io_card.value_label.text()
        assert "Upload " in win.network_card.value_label.text()
        assert "Download " in win.network_card.value_label.text()
        assert "cpu_percent" not in win.cpu_card.subtitle_label.text()
        assert win.cpu_card.source_label.isHidden() is True
        assert win.cpu_card.status_badge.text() == "Normal"

        assert win.tabs.tabText(0) == "Dashboard"
        assert win.tabs.tabText(1) == "Running Programs"
        assert win.tabs.tabText(2) == "Settings && Help"
        assert win.tabs.isAncestorOf(win.overview_combo) is True
        assert win.tabs.isAncestorOf(win.process_combo) is True
        assert win.tabs.isAncestorOf(win.low_overhead_checkbox) is True

        volume_labels = [lbl.text() for lbl in win.disk_volumes_widget.findChildren(QLabel)]
        assert any("Drive C:" in text for text in volume_labels)
        assert any("free of" in text for text in volume_labels)
        assert all("NTFS" not in text for text in volume_labels)
    finally:
        service.stop()


@pytest.mark.ui
def test_health_summary_warns_about_heavy_load_and_nearly_full_drive(qtbot: QtBot) -> None:
    win, service = _create_window(qtbot)
    try:
        win.on_overview_snapshot(_make_overview(cpu_pct=95.0, memory_pct=50.0))
        assert win.health_title_label.text() == "Your PC is working hard right now"
        assert "processor is very busy" in win.health_detail_label.text()
        assert win.cpu_card.status_badge.text() == "Very busy"

        win.on_overview_snapshot(_make_overview(cpu_pct=10.0, memory_pct=50.0, disk_used_pct=95.0))
        assert win.health_title_label.text() == "A drive is almost full"
        assert "Drive C: is almost full" in win.health_detail_label.text()
        volume_labels = [lbl.text() for lbl in win.disk_volumes_widget.findChildren(QLabel)]
        assert any("Almost full" in text for text in volume_labels)
    finally:
        service.stop()


@pytest.mark.ui
def test_unavailable_readings_explain_plainly_without_technical_jargon(qtbot: QtBot) -> None:
    win, service = _create_window(qtbot)
    try:
        win.on_overview_snapshot(_make_overview(valid=False))
        assert win.cpu_card.value_label.text() == "Unavailable"
        assert "starting" in win.cpu_card.subtitle_label.text().lower()
        assert "psutil" not in win.cpu_card.subtitle_label.text()
        assert win.disk_io_card.status_badge.text() == "Access needed"
        assert "Windows did not allow access" in win.disk_io_card.subtitle_label.text()
        assert win.health_title_label.text() == "Almost everything looks normal"
    finally:
        service.stop()


@pytest.mark.ui
def test_idle_process_setting_stays_in_sync_between_settings_and_table(qtbot: QtBot) -> None:
    win, service = _create_window(qtbot)
    try:
        win.show_idle_setting_checkbox.setChecked(True)
        assert win.process_table.show_idle_checkbox.isChecked() is True
        assert win._settings.show_idle_process is True

        win.process_table.show_idle_checkbox.setChecked(False)
        assert win.show_idle_setting_checkbox.isChecked() is False
        assert win._settings.show_idle_process is False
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
