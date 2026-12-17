"""Main PySide6 window for Sentinel PC Release 1 MVP."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import override

from PySide6.QtCore import Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from sentinel_pc import APP_NAME, APP_TAGLINE, __version__
from sentinel_pc.config.defaults import (
    LOW_OVERHEAD_OVERVIEW_INTERVAL_MS,
    LOW_OVERHEAD_PROCESS_INTERVAL_MS,
    OVERVIEW_INTERVAL_CHOICES_MS,
    PROCESS_INTERVAL_CHOICES_MS,
)
from sentinel_pc.config.settings import AppSettings, save_settings
from sentinel_pc.models.metrics import (
    MetricSample,
    MetricStatus,
    OverviewSnapshot,
    ProcessListSnapshot,
    format_bytes,
    format_percent,
    format_rate_bytes_per_sec,
    format_sample,
)
from sentinel_pc.services.collection_service import CollectionService
from sentinel_pc.ui.viewmodels.dashboard_vm import DashboardViewModel
from sentinel_pc.ui.widgets.disk_volumes_widget import DiskVolumesWidget
from sentinel_pc.ui.widgets.live_chart import LiveChartWidget
from sentinel_pc.ui.widgets.metric_card import MetricCard
from sentinel_pc.ui.widgets.process_table import ProcessTableWidget

_APP_STYLESHEET = """
QMainWindow, QWidget#RootContainer, QScrollArea, QWidget#ScrollContent {
    background-color: #0F172A;
    color: #F8FAFC;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QFrame#HeaderBar, QFrame#MetricCard, QFrame#LiveChartCard,
QFrame#DiskVolumesCard, QFrame#AboutCard {
    background-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 10px;
}
QFrame#DiskVolumeRow {
    background-color: #0F172A;
    border: 1px solid #334155;
    border-radius: 6px;
}
QFrame#WarningBanner {
    background-color: #451A03;
    border: 1px solid #F59E0B;
    border-radius: 8px;
}
QLabel#AppTitle {
    font-size: 20px;
    font-weight: 700;
    color: #F8FAFC;
}
QLabel#AppTagline {
    font-size: 12px;
    color: #94A3B8;
}
QLabel#CardTitle, QLabel#ChartTitle, QLabel#SectionTitle {
    font-size: 14px;
    font-weight: 600;
    color: #E2E8F0;
}
QLabel#CardSubtitle, QLabel#ChartState, QLabel#ProcessSummaryLabel {
    font-size: 12px;
    color: #94A3B8;
}
QLabel#CardSource {
    font-size: 11px;
    color: #64748B;
}
QLabel#VolumeName {
    font-size: 13px;
    font-weight: 600;
    color: #E2E8F0;
}
QPushButton {
    background-color: #334155;
    color: #F8FAFC;
    border: 1px solid #475569;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #475569;
}
QPushButton:pressed {
    background-color: #1E293B;
}
QComboBox, QLineEdit {
    background-color: #0F172A;
    color: #F8FAFC;
    border: 1px solid #475569;
    border-radius: 6px;
    padding: 5px 10px;
}
QTabWidget::pane {
    border: 1px solid #334155;
    border-radius: 8px;
    background-color: #0F172A;
    padding: 8px;
}
QTabBar::tab {
    background-color: #1E293B;
    color: #94A3B8;
    border: 1px solid #334155;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 18px;
    margin-right: 4px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #0F172A;
    color: #38BDF8;
    border-bottom: 2px solid #38BDF8;
}
QTableView {
    background-color: #0B1220;
    alternate-background-color: #131C31;
    color: #E2E8F0;
    gridline-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 6px;
    selection-background-color: #1D4ED8;
}
QHeaderView::section {
    background-color: #1E293B;
    color: #CBD5E1;
    border: none;
    border-right: 1px solid #334155;
    border-bottom: 1px solid #334155;
    padding: 6px 8px;
    font-weight: 600;
}
QProgressBar {
    background-color: #1E293B;
    border-radius: 4px;
}
QProgressBar::chunk {
    background-color: #38BDF8;
    border-radius: 4px;
}
QStatusBar {
    background-color: #0B1220;
    color: #94A3B8;
    border-top: 1px solid #334155;
}
"""


def _combine_pair_status(first: MetricSample, second: MetricSample) -> MetricStatus:
    if first.status == MetricStatus.VALID and second.status == MetricStatus.VALID:
        return MetricStatus.VALID
    for candidate in (MetricStatus.ERROR, MetricStatus.PERMISSION_DENIED, MetricStatus.UNAVAILABLE):
        if first.status == candidate or second.status == candidate:
            return candidate
    return MetricStatus.UNAVAILABLE


def _format_interval_label(interval_ms: int) -> str:
    if interval_ms % 1000 == 0:
        return f"{interval_ms // 1000} s"
    return f"{interval_ms / 1000:.1f} s"


class MainWindow(QMainWindow):
    """Sentinel PC MVP desktop dashboard window."""

    def __init__(
        self,
        settings: AppSettings,
        collection_service: CollectionService,
        startup_warning: str | None = None,
        settings_path: Path | None = None,
        save_fn: Callable[[AppSettings, Path | None], bool] = save_settings,
        persist_settings: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — {APP_TAGLINE}")
        self.resize(settings.window_width, settings.window_height)
        self.setMinimumSize(900, 640)
        self.setStyleSheet(_APP_STYLESHEET)

        self._settings = settings
        self._service = collection_service
        self._settings_path = settings_path
        self._save_fn = save_fn
        self._persist_settings = persist_settings
        self._paused = False
        self._viewmodel = DashboardViewModel(max_points=settings.chart_history_points)

        self._saved_overview_ms = settings.overview_interval_ms
        self._saved_process_ms = settings.process_interval_ms

        root = QWidget()
        root.setObjectName("RootContainer")
        self.setCentralWidget(root)

        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(14, 14, 14, 10)
        main_layout.setSpacing(12)

        main_layout.addWidget(self._build_header_bar())
        self._warning_banner = self._build_warning_banner()
        main_layout.addWidget(self._warning_banner)
        if startup_warning:
            self.show_warning(startup_warning)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("MainTabs")
        self.tabs.addTab(self._build_overview_tab(), "Overview")
        self.tabs.addTab(self._build_processes_tab(), "Processes")
        self.tabs.addTab(self._build_about_tab(), "About && Limitations")
        main_layout.addWidget(self.tabs, stretch=1)

        self._status_left = QLabel("Initializing collector...")
        self._status_right = QLabel("Read-Only • Local-First (No Telemetry)")
        self.statusBar().addWidget(self._status_left, stretch=1)
        self.statusBar().addPermanentWidget(self._status_right)

        self._wire_signals()
        self._apply_initial_control_state()

    def _build_header_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("HeaderBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        tagline = QLabel(f"{APP_TAGLINE}  •  Read-Only Monitor (Standard User)")
        tagline.setObjectName("AppTagline")
        title_col.addWidget(title)
        title_col.addWidget(tagline)
        layout.addLayout(title_col)
        layout.addStretch(1)

        self.live_badge = QLabel("Live")
        self.live_badge.setObjectName("LiveBadge")
        layout.addWidget(self.live_badge)

        self.pause_button = QPushButton("Pause")
        self.pause_button.setObjectName("PauseButton")
        self._update_live_badge(paused=False)
        layout.addWidget(self.pause_button)

        self.refresh_button = QPushButton("Refresh Now")
        self.refresh_button.setObjectName("RefreshButton")
        layout.addWidget(self.refresh_button)

        layout.addWidget(QLabel("Overview:"))
        self.overview_combo = QComboBox()
        self.overview_combo.setObjectName("OverviewIntervalCombo")
        for ms in OVERVIEW_INTERVAL_CHOICES_MS:
            self.overview_combo.addItem(_format_interval_label(ms), ms)
        layout.addWidget(self.overview_combo)

        layout.addWidget(QLabel("Processes:"))
        self.process_combo = QComboBox()
        self.process_combo.setObjectName("ProcessIntervalCombo")
        for ms in PROCESS_INTERVAL_CHOICES_MS:
            self.process_combo.addItem(_format_interval_label(ms), ms)
        layout.addWidget(self.process_combo)

        self.low_overhead_checkbox = QCheckBox("Low-Overhead Mode")
        self.low_overhead_checkbox.setObjectName("LowOverheadCheckbox")
        layout.addWidget(self.low_overhead_checkbox)

        return bar

    def _build_warning_banner(self) -> QFrame:
        banner = QFrame()
        banner.setObjectName("WarningBanner")
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(10)

        self._warning_label = QLabel("")
        self._warning_label.setWordWrap(True)
        self._warning_label.setStyleSheet("color: #FEF3C7; font-weight: 500;")
        dismiss_btn = QPushButton("Dismiss")
        dismiss_btn.clicked.connect(banner.hide)

        layout.addWidget(self._warning_label, stretch=1)
        layout.addWidget(dismiss_btn)
        banner.hide()
        return banner

    def _build_overview_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        content.setObjectName("ScrollContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(4, 4, 4, 8)
        layout.setSpacing(12)

        cards_grid = QGridLayout()
        cards_grid.setSpacing(12)

        self.cpu_card = MetricCard("CPU Utilization", "#38BDF8")
        self.memory_card = MetricCard("Physical Memory (RAM)", "#34D399")
        self.disk_io_card = MetricCard("Disk I/O Throughput", "#FBBF24")
        self.network_card = MetricCard("Network Throughput", "#A78BFA")

        cards_grid.addWidget(self.cpu_card, 0, 0)
        cards_grid.addWidget(self.memory_card, 0, 1)
        cards_grid.addWidget(self.disk_io_card, 0, 2)
        cards_grid.addWidget(self.network_card, 0, 3)
        layout.addLayout(cards_grid)

        charts_grid = QGridLayout()
        charts_grid.setSpacing(12)

        self.cpu_mem_chart = LiveChartWidget(
            title="CPU & Memory Utilization",
            y_unit="%",
            series_specs=[("CPU %", "#38BDF8"), ("Memory %", "#34D399")],
            y_range=(0.0, 100.0),
        )
        self.disk_chart = LiveChartWidget(
            title="Disk Read & Write Throughput",
            y_unit="KiB/s",
            series_specs=[("Read KiB/s", "#FBBF24"), ("Write KiB/s", "#FB923C")],
        )
        self.network_chart = LiveChartWidget(
            title="Network Upload & Download Throughput",
            y_unit="KiB/s",
            series_specs=[("Upload KiB/s", "#A78BFA"), ("Download KiB/s", "#2DD4BF")],
        )

        charts_grid.addWidget(self.cpu_mem_chart, 0, 0, 1, 2)
        charts_grid.addWidget(self.disk_chart, 1, 0)
        charts_grid.addWidget(self.network_chart, 1, 1)
        layout.addLayout(charts_grid)

        self.disk_volumes_widget = DiskVolumesWidget()
        layout.addWidget(self.disk_volumes_widget)
        layout.addStretch(1)

        scroll.setWidget(content)
        return scroll

    def _build_processes_tab(self) -> QWidget:
        self.process_table = ProcessTableWidget(show_idle_default=self._settings.show_idle_process)
        return self.process_table

    def _build_about_tab(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)

        card = QFrame()
        card.setObjectName("AboutCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(10)

        heading = QLabel(f"{APP_NAME} v{__version__} (Release 1 MVP)")
        heading.setObjectName("SectionTitle")

        body = QLabel(
            "Sentinel PC is a local-first, read-only Windows system monitor.\n\n"
            "Design guarantees in this release:\n"
            "• Runs with standard (non-administrator) user privileges.\n"
            "• Does not terminate processes, edit services, alter startup items, or tweaks.\n"
            "• Does not collect command lines, environment variables, browser data, or files.\n"
            "• Initiates zero outbound network connections or telemetry.\n"
            "• Never substitutes 0 for unavailable, warming-up, or permission-denied sensors.\n\n"
            "Known MVP scope boundaries:\n"
            "• SQLite history, diagnostic rule explanations, and GPU/temperature hardware adapters "
            "are planned for later verified releases.\n"
            "• Protected Windows kernel processes may appear as <Protected / Unknown> or under "
            "Restricted processes without elevating permissions."
        )
        body.setWordWrap(True)
        body.setStyleSheet("color: #CBD5E1; line-height: 1.45;")

        self.about_overhead_label = QLabel("Self-overhead: awaiting measurement...")
        self.about_overhead_label.setObjectName("CardSubtitle")

        card_layout.addWidget(heading)
        card_layout.addWidget(body)
        card_layout.addWidget(self.about_overhead_label)
        card_layout.addStretch(1)

        layout.addWidget(card)
        layout.addStretch(1)
        return container

    def _wire_signals(self) -> None:
        self.pause_button.clicked.connect(self._on_pause_clicked)
        self.refresh_button.clicked.connect(self._service.request_refresh)
        self.overview_combo.currentIndexChanged.connect(self._on_interval_changed)
        self.process_combo.currentIndexChanged.connect(self._on_interval_changed)
        self.low_overhead_checkbox.toggled.connect(self._on_low_overhead_toggled)
        self.process_table.show_idle_checkbox.toggled.connect(self._on_show_idle_toggled)

        self._service.overview_ready.connect(self.on_overview_snapshot)
        self._service.processes_ready.connect(self.on_process_snapshot)
        self._service.worker_error.connect(self.show_warning)
        self._service.paused_changed.connect(self._on_paused_state_changed)

    def _select_combo_value(self, combo: QComboBox, target_ms: int) -> None:
        idx = combo.findData(target_ms)
        if idx >= 0:
            combo.setCurrentIndex(idx)
            return
        # Find nearest supported option if a custom value was saved.
        best_idx = 0
        best_diff = abs(int(combo.itemData(0)) - target_ms)
        for i in range(1, combo.count()):
            diff = abs(int(combo.itemData(i)) - target_ms)
            if diff < best_diff:
                best_diff = diff
                best_idx = i
        combo.setCurrentIndex(best_idx)

    def _apply_initial_control_state(self) -> None:
        self.overview_combo.blockSignals(True)
        self.process_combo.blockSignals(True)
        self.low_overhead_checkbox.blockSignals(True)

        self._select_combo_value(self.overview_combo, self._settings.overview_interval_ms)
        self._select_combo_value(self.process_combo, self._settings.process_interval_ms)
        self.low_overhead_checkbox.setChecked(self._settings.low_overhead_mode)
        self.overview_combo.setEnabled(not self._settings.low_overhead_mode)
        self.process_combo.setEnabled(not self._settings.low_overhead_mode)

        self.overview_combo.blockSignals(False)
        self.process_combo.blockSignals(False)
        self.low_overhead_checkbox.blockSignals(False)

    def _update_live_badge(self, paused: bool) -> None:
        if paused:
            self.live_badge.setText("Paused")
            self.live_badge.setStyleSheet(
                "color: #FBBF24; background-color: #451A03; border: 1px solid #F59E0B; "
                "border-radius: 10px; padding: 3px 10px; font-weight: 700;"
            )
            self.pause_button.setText("Resume")
        else:
            self.live_badge.setText("Live")
            self.live_badge.setStyleSheet(
                "color: #34D399; background-color: #064E3B; border: 1px solid #10B981; "
                "border-radius: 10px; padding: 3px 10px; font-weight: 700;"
            )
            self.pause_button.setText("Pause")

    @Slot()
    def _on_pause_clicked(self) -> None:
        self._service.set_paused(not self._paused)

    @Slot(bool)
    def _on_paused_state_changed(self, paused: bool) -> None:
        self._paused = paused
        self._update_live_badge(paused)
        state_word = "Paused" if paused else "Live"
        self._status_left.setText(f"Status: {state_word}")

    @Slot(int)
    def _on_interval_changed(self, _index: int) -> None:
        if self.low_overhead_checkbox.isChecked():
            return
        overview_ms = int(self.overview_combo.currentData())
        process_ms = int(self.process_combo.currentData())
        self._saved_overview_ms = overview_ms
        self._saved_process_ms = process_ms
        self._settings = AppSettings(
            overview_interval_ms=overview_ms,
            process_interval_ms=process_ms,
            chart_history_points=self._settings.chart_history_points,
            low_overhead_mode=False,
            show_idle_process=self._settings.show_idle_process,
            window_width=self.width(),
            window_height=self.height(),
        )
        self._service.set_intervals(overview_ms, process_ms)

    @Slot(bool)
    def _on_low_overhead_toggled(self, enabled: bool) -> None:
        self.overview_combo.setEnabled(not enabled)
        self.process_combo.setEnabled(not enabled)
        if enabled:
            overview_ms = LOW_OVERHEAD_OVERVIEW_INTERVAL_MS
            process_ms = LOW_OVERHEAD_PROCESS_INTERVAL_MS
        else:
            overview_ms = self._saved_overview_ms
            process_ms = self._saved_process_ms
        self._settings = AppSettings(
            overview_interval_ms=overview_ms,
            process_interval_ms=process_ms,
            chart_history_points=self._settings.chart_history_points,
            low_overhead_mode=enabled,
            show_idle_process=self._settings.show_idle_process,
            window_width=self.width(),
            window_height=self.height(),
        )
        self._service.set_intervals(overview_ms, process_ms)

    @Slot(bool)
    def _on_show_idle_toggled(self, show_idle: bool) -> None:
        self._settings = AppSettings(
            overview_interval_ms=self._settings.overview_interval_ms,
            process_interval_ms=self._settings.process_interval_ms,
            chart_history_points=self._settings.chart_history_points,
            low_overhead_mode=self._settings.low_overhead_mode,
            show_idle_process=show_idle,
            window_width=self.width(),
            window_height=self.height(),
        )

    @Slot(str)
    def show_warning(self, message: str) -> None:
        """Display a non-blocking operational or recovery banner."""
        self._warning_label.setText(message)
        self._warning_banner.show()

    @Slot(object)
    def on_overview_snapshot(self, snapshot: OverviewSnapshot) -> None:
        """Render an immutable overview snapshot and update bounded charts."""
        self._update_cpu_card(snapshot)
        self._update_memory_card(snapshot)
        self._update_disk_io_card(snapshot)
        self._update_network_card(snapshot)

        self.disk_volumes_widget.update_volumes(snapshot.disk.volumes)

        series = self._viewmodel.push_overview(snapshot)
        self.cpu_mem_chart.update_series(
            series.x_indices,
            {"CPU %": series.cpu_percent, "Memory %": series.memory_percent},
        )
        self.disk_chart.update_series(
            series.x_indices,
            {"Read KiB/s": series.disk_read_kib_s, "Write KiB/s": series.disk_write_kib_s},
        )
        self.network_chart.update_series(
            series.x_indices,
            {"Upload KiB/s": series.net_upload_kib_s, "Download KiB/s": series.net_download_kib_s},
        )

        local_time = snapshot.timestamp_utc.astimezone().strftime("%H:%M:%S")
        state_word = "Paused" if self._paused else "Live"
        self._status_left.setText(f"Status: {state_word}  •  Last sample: {local_time}")

        rss_text = format_bytes(snapshot.self_rss_bytes, unavailable_text="N/A")
        cpu_text = format_percent(snapshot.self_cpu_percent, decimals=2, unavailable_text="warming")
        overhead_msg = f"Self Overhead: {rss_text} RAM, {cpu_text} CPU"
        self._status_right.setText(f"{overhead_msg}  •  Local-First (No Telemetry)")
        self.about_overhead_label.setText(overhead_msg)

    def _update_cpu_card(self, snapshot: OverviewSnapshot) -> None:
        cpu = snapshot.cpu
        freq_text = (
            format_sample(cpu.frequency_current)
            if cpu.frequency_current.is_valid
            else "Freq unavailable"
        )
        cores_parts: list[str] = []
        if cpu.physical_cores.is_valid and cpu.physical_cores.value is not None:
            cores_parts.append(f"{cpu.physical_cores.value}C")
        if cpu.logical_cores.is_valid and cpu.logical_cores.value is not None:
            cores_parts.append(f"{cpu.logical_cores.value}T")
        cores_text = " / ".join(cores_parts) if cores_parts else "Cores unavailable"
        self.cpu_card.set_reading(
            value_text=format_sample(cpu.utilization_total),
            subtitle_text=f"{freq_text}  •  {cores_text}",
            status=cpu.utilization_total.status,
            source=cpu.utilization_total.source,
            details=cpu.utilization_total.details,
        )

    def _update_memory_card(self, snapshot: OverviewSnapshot) -> None:
        mem = snapshot.memory
        subtitle = (
            f"{format_bytes(mem.used.value)} / {format_bytes(mem.total.value)} "
            f"({format_bytes(mem.available.value)} free)"
            if mem.utilization_percent.is_valid
            else "Physical memory counters inaccessible"
        )
        self.memory_card.set_reading(
            value_text=format_sample(mem.utilization_percent),
            subtitle_text=subtitle,
            status=mem.utilization_percent.status,
            source=mem.utilization_percent.source,
            details=mem.utilization_percent.details,
        )

    def _update_disk_io_card(self, snapshot: OverviewSnapshot) -> None:
        read_s = snapshot.disk.read_bytes_per_sec
        write_s = snapshot.disk.write_bytes_per_sec
        pair_status = _combine_pair_status(read_s, write_s)
        if pair_status == MetricStatus.VALID:
            read_val = float(read_s.value) if read_s.value is not None else None
            write_val = float(write_s.value) if write_s.value is not None else None
            value_text = (
                f"R {format_rate_bytes_per_sec(read_val)} | "
                f"W {format_rate_bytes_per_sec(write_val)}"
            )
            subtitle = "Cumulative disk I/O counter delta"
            detail = None
        else:
            value_text = ""
            subtitle = "Disk I/O rate"
            detail = read_s.details or write_s.details
        self.disk_io_card.set_reading(
            value_text=value_text,
            subtitle_text=subtitle,
            status=pair_status,
            source=read_s.source,
            details=detail,
        )

    def _update_network_card(self, snapshot: OverviewSnapshot) -> None:
        up_s = snapshot.network.upload_bytes_per_sec
        down_s = snapshot.network.download_bytes_per_sec
        pair_status = _combine_pair_status(up_s, down_s)
        if pair_status == MetricStatus.VALID:
            up_val = float(up_s.value) if up_s.value is not None else None
            down_val = float(down_s.value) if down_s.value is not None else None
            value_text = (
                f"↑ {format_rate_bytes_per_sec(up_val)} | ↓ {format_rate_bytes_per_sec(down_val)}"
            )
            subtitle = "Aggregate NIC upload & download rate"
            detail = None
        else:
            value_text = ""
            subtitle = "Network throughput"
            detail = up_s.details or down_s.details
        self.network_card.set_reading(
            value_text=value_text,
            subtitle_text=subtitle,
            status=pair_status,
            source=up_s.source,
            details=detail,
        )

    @Slot(object)
    def on_process_snapshot(self, snapshot: ProcessListSnapshot) -> None:
        """Update the process table model on the main Qt thread."""
        self.process_table.update_snapshot(snapshot)

    @override
    def closeEvent(self, event: QCloseEvent) -> None:
        """Persist settings and shut down background collection cleanly."""
        if self._persist_settings:
            updated = AppSettings(
                overview_interval_ms=self._saved_overview_ms
                if self._settings.low_overhead_mode
                else self._settings.overview_interval_ms,
                process_interval_ms=self._saved_process_ms
                if self._settings.low_overhead_mode
                else self._settings.process_interval_ms,
                chart_history_points=self._settings.chart_history_points,
                low_overhead_mode=self._settings.low_overhead_mode,
                show_idle_process=self.process_table.show_idle_checkbox.isChecked(),
                window_width=max(900, self.width()),
                window_height=max(640, self.height()),
            )
            self._save_fn(updated, self._settings_path)
        self._service.stop()
        event.accept()
