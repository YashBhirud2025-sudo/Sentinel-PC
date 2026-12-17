"""Main PySide6 window for Sentinel PC — simple, plain-language dashboard."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import override

from PySide6.QtCore import Qt, Slot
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
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from sentinel_pc import APP_NAME, __version__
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
from sentinel_pc.ui.widgets.disk_volumes_widget import DiskVolumesWidget, _drive_display_name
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
QScrollArea {
    border: none;
}
QFrame#HeaderBar, QFrame#MetricCard, QFrame#LiveChartCard,
QFrame#DiskVolumesCard, QFrame#InfoCard, QFrame#SettingsCard, QFrame#HealthCard {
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
QLabel#CardTitle {
    font-size: 13px;
}
QLabel#ChartTitle {
    font-size: 13px;
}
QLabel#CardSubtitle, QLabel#ChartState, QLabel#ProcessSummaryLabel, QLabel#ChartHint,
QLabel#ProcessHelperLabel, QLabel#HealthDetail {
    font-size: 12px;
    color: #94A3B8;
}
QLabel#HealthTitle {
    font-size: 16px;
    font-weight: 700;
    color: #F8FAFC;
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
    padding: 6px 14px;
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
QComboBox:disabled {
    color: #64748B;
    border-color: #334155;
}
QCheckBox {
    color: #E2E8F0;
    spacing: 8px;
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

_HEALTH_TONES = {
    "good": ("#0B3B33", "#10B981", "#34D399"),
    "warn": ("#3B2A0A", "#F59E0B", "#FBBF24"),
    "bad": ("#3B0D0D", "#EF4444", "#F87171"),
    "neutral": ("#1E293B", "#334155", "#94A3B8"),
}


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


def _plain_unavailable_text(status: MetricStatus, what: str, starting: str) -> str:
    if status == MetricStatus.PERMISSION_DENIED:
        return f"Windows did not allow access to {what}."
    if status == MetricStatus.ERROR:
        return f"Something went wrong while reading {what}."
    return starting


def _usage_badge(
    value: float | None,
    *,
    high_label: str,
    medium_label: str,
    high_threshold: float = 85.0,
    medium_threshold: float = 75.0,
) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    if value >= high_threshold:
        return high_label, "bad"
    if value >= medium_threshold:
        return medium_label, "warn"
    return "Normal", "ok"


class MainWindow(QMainWindow):
    """Sentinel PC desktop dashboard window with a simple, friendly layout."""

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
        self.setWindowTitle(f"{APP_NAME} — Your PC at a Glance")
        self.resize(settings.window_width, settings.window_height)
        self.setMinimumSize(900, 640)
        self.setStyleSheet(_APP_STYLESHEET)

        self._settings = settings
        self._service = collection_service
        self._settings_path = settings_path
        self._save_fn = save_fn
        self._persist_settings = persist_settings
        self._paused = False
        self._last_update_text: str | None = None
        self._viewmodel = DashboardViewModel(max_points=settings.chart_history_points)

        self._saved_overview_ms = settings.overview_interval_ms
        self._saved_process_ms = settings.process_interval_ms

        root = QWidget()
        root.setObjectName("RootContainer")
        self.setCentralWidget(root)

        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(14, 14, 14, 10)
        main_layout.setSpacing(10)

        main_layout.addWidget(self._build_header_bar())
        self._warning_banner = self._build_warning_banner()
        main_layout.addWidget(self._warning_banner)
        if startup_warning:
            self.show_warning(startup_warning)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("MainTabs")
        self.tabs.addTab(self._build_overview_tab(), "Dashboard")
        self.tabs.addTab(self._build_processes_tab(), "Running Programs")
        self.tabs.addTab(self._build_settings_tab(), "Settings && Help")
        main_layout.addWidget(self.tabs, stretch=1)

        self._status_left = QLabel("Starting up...")
        self._status_right = QLabel("Private & read-only — nothing leaves your PC")
        self.statusBar().addWidget(self._status_left, stretch=1)
        self.statusBar().addPermanentWidget(self._status_right)

        self._wire_signals()
        self._apply_initial_control_state()

    def _build_header_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("HeaderBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        tagline = QLabel("A simple, safe view of your PC's health")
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

    def _build_health_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("HealthCard")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        self.health_dot = QLabel("●")
        self.health_dot.setObjectName("HealthDot")
        self.health_dot.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.health_dot.setStyleSheet("color: #94A3B8; font-size: 20px; font-weight: 700;")

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.health_title_label = QLabel("Checking your PC...")
        self.health_title_label.setObjectName("HealthTitle")
        self.health_detail_label = QLabel("Gathering the first readings. This only takes a moment.")
        self.health_detail_label.setObjectName("HealthDetail")
        self.health_detail_label.setWordWrap(True)
        text_col.addWidget(self.health_title_label)
        text_col.addWidget(self.health_detail_label)

        layout.addWidget(self.health_dot, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(text_col, stretch=1)
        self.health_card = card
        self._set_health_state(
            "Checking your PC...",
            "Gathering the first readings. This only takes a moment.",
            "neutral",
        )
        return card

    def _set_health_state(self, title: str, detail: str, tone: str) -> None:
        bg, border, dot = _HEALTH_TONES.get(tone, _HEALTH_TONES["neutral"])
        self.health_card.setStyleSheet(
            f"QFrame#HealthCard {{ background-color: {bg}; border: 1px solid {border}; "
            "border-radius: 10px; }"
        )
        self.health_dot.setStyleSheet(f"color: {dot}; font-size: 20px; font-weight: 700;")
        self.health_title_label.setText(title)
        self.health_detail_label.setText(detail)

    def _build_overview_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("ScrollContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(4, 4, 8, 8)
        layout.setSpacing(12)

        layout.addWidget(self._build_health_card())

        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(12)

        self.cpu_card = MetricCard("Processor (CPU)", "#38BDF8")
        self.memory_card = MetricCard("Memory (RAM)", "#34D399")
        self.disk_io_card = MetricCard("Disk Activity", "#FBBF24", value_font_size=16)
        self.network_card = MetricCard("Network", "#A78BFA", value_font_size=16)

        cards = (self.cpu_card, self.memory_card, self.disk_io_card, self.network_card)
        for column, card in enumerate(cards):
            cards_grid.addWidget(card, 0, column)
            cards_grid.setColumnStretch(column, 1)
        layout.addLayout(cards_grid)

        activity_header = QVBoxLayout()
        activity_header.setSpacing(2)
        activity_title = QLabel("Activity over time")
        activity_title.setObjectName("SectionTitle")
        activity_subtitle = QLabel("A live picture of how your PC is performing.")
        activity_subtitle.setObjectName("CardSubtitle")
        activity_header.addWidget(activity_title)
        activity_header.addWidget(activity_subtitle)
        layout.addLayout(activity_header)

        charts_grid = QGridLayout()
        charts_grid.setSpacing(12)
        charts_grid.setColumnStretch(0, 1)
        charts_grid.setColumnStretch(1, 1)

        self.cpu_mem_chart = LiveChartWidget(
            title="Processor & Memory Use",
            y_unit="%",
            series_specs=[("Processor", "#38BDF8"), ("Memory", "#34D399")],
            y_range=(0.0, 100.0),
            hint="Higher means your PC is working harder. Below 70% is usually comfortable.",
        )
        self.disk_chart = LiveChartWidget(
            title="Disk Activity",
            y_unit="KiB/s",
            series_specs=[("Reading", "#FBBF24"), ("Writing", "#FB923C")],
            hint="How fast data is being read from and written to your drives.",
        )
        self.network_chart = LiveChartWidget(
            title="Internet Activity",
            y_unit="KiB/s",
            series_specs=[("Upload", "#A78BFA"), ("Download", "#2DD4BF")],
            hint="How fast data is going out (upload) and coming in (download).",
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

    def _make_info_card(self) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("InfoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 16)
        card_layout.setSpacing(8)
        return card, card_layout

    def _build_settings_tab(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(12)

        # Update speed card (technical controls tucked away from the main dashboard).
        speed_card = QFrame()
        speed_card.setObjectName("SettingsCard")
        speed_layout = QVBoxLayout(speed_card)
        speed_layout.setContentsMargins(20, 16, 20, 16)
        speed_layout.setSpacing(10)

        speed_heading = QLabel("Update speed")
        speed_heading.setObjectName("SectionTitle")
        speed_desc = QLabel(
            "Choose how often Sentinel PC checks your PC. Slower updates use less battery and "
            "processor power."
        )
        speed_desc.setObjectName("CardSubtitle")
        speed_desc.setWordWrap(True)
        speed_layout.addWidget(speed_heading)
        speed_layout.addWidget(speed_desc)

        overview_row = QHBoxLayout()
        overview_row.setSpacing(10)
        overview_label = QLabel("Dashboard refresh rate")
        self.overview_combo = QComboBox()
        self.overview_combo.setObjectName("OverviewIntervalCombo")
        self.overview_combo.setMinimumWidth(110)
        for ms in OVERVIEW_INTERVAL_CHOICES_MS:
            self.overview_combo.addItem(_format_interval_label(ms), ms)
        overview_row.addWidget(overview_label)
        overview_row.addStretch(1)
        overview_row.addWidget(self.overview_combo)
        speed_layout.addLayout(overview_row)

        process_row = QHBoxLayout()
        process_row.setSpacing(10)
        process_label = QLabel("Program list refresh rate")
        self.process_combo = QComboBox()
        self.process_combo.setObjectName("ProcessIntervalCombo")
        self.process_combo.setMinimumWidth(110)
        for ms in PROCESS_INTERVAL_CHOICES_MS:
            self.process_combo.addItem(_format_interval_label(ms), ms)
        process_row.addWidget(process_label)
        process_row.addStretch(1)
        process_row.addWidget(self.process_combo)
        speed_layout.addLayout(process_row)

        self.low_overhead_checkbox = QCheckBox(
            "Low-Overhead Mode — update less often and use less power"
        )
        self.low_overhead_checkbox.setObjectName("LowOverheadCheckbox")
        speed_layout.addWidget(self.low_overhead_checkbox)

        self.low_overhead_hint = QLabel(
            "When Low-Overhead Mode is on, both refresh rates switch to slower, power-saving "
            "values automatically."
        )
        self.low_overhead_hint.setObjectName("CardSubtitle")
        self.low_overhead_hint.setWordWrap(True)
        speed_layout.addWidget(self.low_overhead_hint)

        self.show_idle_setting_checkbox = QCheckBox(
            "Show the hidden Windows 'System Idle' entry in Running Programs (advanced)"
        )
        self.show_idle_setting_checkbox.setObjectName("ShowIdleSettingCheckbox")
        self.show_idle_setting_checkbox.setChecked(
            self.process_table.show_idle_checkbox.isChecked()
        )
        speed_layout.addWidget(self.show_idle_setting_checkbox)
        layout.addWidget(speed_card)

        # Help card.
        help_card, help_layout = self._make_info_card()
        help_heading = QLabel("How to read this app")
        help_heading.setObjectName("SectionTitle")
        help_body = QLabel(
            "• A percentage shows how much of that part of your PC is being used right now.\n"
            "• A green 'Normal' badge means the reading is in a healthy range. 'Busy' or "
            "'Very busy' means your PC is working harder than usual.\n"
            "• 'Starting', 'Access needed', or 'Problem' means that reading is not available "
            "right now. Sentinel PC never makes up a number.\n"
            "• If your PC feels slow, close programs you are not using and check the Running "
            "Programs tab to see what is using the most processor or memory."
        )
        help_body.setObjectName("CardSubtitle")
        help_body.setWordWrap(True)
        help_body.setStyleSheet("color: #CBD5E1; line-height: 1.45;")
        help_layout.addWidget(help_heading)
        help_layout.addWidget(help_body)
        layout.addWidget(help_card)

        # Privacy & safety card (simplified About).
        info_card, info_layout = self._make_info_card()
        info_heading = QLabel(f"Privacy & safety  ·  Sentinel PC v{__version__}")
        info_heading.setObjectName("SectionTitle")
        info_body = QLabel(
            "• Sentinel PC only watches your PC. It never closes programs, changes settings, "
            "or deletes files.\n"
            "• It works completely offline and never sends information anywhere.\n"
            "• It does not read your files, passwords, messages, or browsing history.\n"
            "• It runs as a normal user, so it does not need administrator permission.\n"
            "• Some protected system programs may be hidden by Windows; Sentinel PC leaves "
            "them out instead of guessing."
        )
        info_body.setObjectName("CardSubtitle")
        info_body.setWordWrap(True)
        info_body.setStyleSheet("color: #CBD5E1; line-height: 1.45;")

        self.about_overhead_label = QLabel(
            "Sentinel PC's own resource use will appear here shortly."
        )
        self.about_overhead_label.setObjectName("CardSubtitle")
        self.about_overhead_label.setWordWrap(True)

        info_layout.addWidget(info_heading)
        info_layout.addWidget(info_body)
        info_layout.addWidget(self.about_overhead_label)
        layout.addWidget(info_card)
        layout.addStretch(1)
        return container

    def _wire_signals(self) -> None:
        self.pause_button.clicked.connect(self._on_pause_clicked)
        self.refresh_button.clicked.connect(self._service.request_refresh)
        self.overview_combo.currentIndexChanged.connect(self._on_interval_changed)
        self.process_combo.currentIndexChanged.connect(self._on_interval_changed)
        self.low_overhead_checkbox.toggled.connect(self._on_low_overhead_toggled)
        self.process_table.show_idle_checkbox.toggled.connect(self._on_show_idle_toggled)
        self.process_table.show_idle_checkbox.toggled.connect(
            self.show_idle_setting_checkbox.setChecked
        )
        self.show_idle_setting_checkbox.toggled.connect(
            self.process_table.show_idle_checkbox.setChecked
        )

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
                "border-radius: 10px; padding: 3px 12px; font-weight: 700;"
            )
            self.pause_button.setText("Resume")
        else:
            self.live_badge.setText("Live")
            self.live_badge.setStyleSheet(
                "color: #34D399; background-color: #064E3B; border: 1px solid #10B981; "
                "border-radius: 10px; padding: 3px 12px; font-weight: 700;"
            )
            self.pause_button.setText("Pause")

    def _refresh_status_text(self) -> None:
        if self._paused:
            if self._last_update_text:
                self._status_left.setText(f"Paused — last updated {self._last_update_text}")
            else:
                self._status_left.setText("Paused")
            return
        if self._last_update_text:
            self._status_left.setText(f"Live — last updated {self._last_update_text}")
        else:
            self._status_left.setText("Starting up...")

    @Slot()
    def _on_pause_clicked(self) -> None:
        self._service.set_paused(not self._paused)

    @Slot(bool)
    def _on_paused_state_changed(self, paused: bool) -> None:
        self._paused = paused
        self._update_live_badge(paused)
        self._refresh_status_text()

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
        self._update_health_summary(snapshot)

        self.disk_volumes_widget.update_volumes(snapshot.disk.volumes)

        series = self._viewmodel.push_overview(snapshot)
        self.cpu_mem_chart.update_series(
            series.x_indices,
            {"Processor": series.cpu_percent, "Memory": series.memory_percent},
        )
        self.disk_chart.update_series(
            series.x_indices,
            {"Reading": series.disk_read_kib_s, "Writing": series.disk_write_kib_s},
        )
        self.network_chart.update_series(
            series.x_indices,
            {"Upload": series.net_upload_kib_s, "Download": series.net_download_kib_s},
        )

        self._last_update_text = snapshot.timestamp_utc.astimezone().strftime("%H:%M:%S")
        self._refresh_status_text()
        self._update_self_overhead(snapshot)

    def _update_self_overhead(self, snapshot: OverviewSnapshot) -> None:
        if snapshot.self_rss_bytes is None:
            self.about_overhead_label.setText(
                "Sentinel PC's own resource use will appear here shortly."
            )
            return
        rss_text = format_bytes(snapshot.self_rss_bytes, unavailable_text="—")
        message = f"Sentinel PC itself is using about {rss_text} of memory"
        if snapshot.self_cpu_percent is not None:
            cpu_text = format_percent(snapshot.self_cpu_percent, decimals=1)
            message += f" and {cpu_text} of your processor"
        self.about_overhead_label.setText(message + ".")

    def _update_health_summary(self, snapshot: OverviewSnapshot) -> None:
        local_time = snapshot.timestamp_utc.astimezone().strftime("%H:%M:%S")
        cpu_sample = snapshot.cpu.utilization_total
        mem_sample = snapshot.memory.utilization_percent
        read_sample = snapshot.disk.read_bytes_per_sec
        write_sample = snapshot.disk.write_bytes_per_sec
        up_sample = snapshot.network.upload_bytes_per_sec
        down_sample = snapshot.network.download_bytes_per_sec
        statuses = (
            cpu_sample.status,
            mem_sample.status,
            read_sample.status,
            write_sample.status,
            up_sample.status,
            down_sample.status,
        )

        cpu_val = (
            float(cpu_sample.value)
            if cpu_sample.is_valid and cpu_sample.value is not None
            else None
        )
        mem_val = (
            float(mem_sample.value)
            if mem_sample.is_valid and mem_sample.value is not None
            else None
        )

        if any(status == MetricStatus.ERROR for status in statuses):
            self._set_health_state(
                "Something needs attention",
                "One of the readings ran into a problem. Check the cards below for details.",
                "bad",
            )
            return

        problems: list[str] = []
        cpu_high = cpu_val is not None and cpu_val >= 85.0
        mem_high = mem_val is not None and mem_val >= 85.0
        if cpu_high and cpu_val is not None:
            problems.append(
                f"Your processor is very busy right now ({format_percent(cpu_val, decimals=0)})."
            )
        if mem_high and mem_val is not None:
            problems.append(f"Your memory is almost full ({format_percent(mem_val, decimals=0)}).")
        for vol in snapshot.disk.volumes:
            if (
                vol.used_percent.is_valid
                and vol.used_percent.value is not None
                and float(vol.used_percent.value) >= 90.0
            ):
                drive = _drive_display_name(vol.mountpoint, vol.device)
                pct_text = format_percent(float(vol.used_percent.value), decimals=0)
                problems.append(f"{drive} is almost full ({pct_text} used).")
        if problems:
            title = (
                "Your PC is working hard right now"
                if (cpu_high or mem_high)
                else ("A drive is almost full")
            )
            self._set_health_state(
                title,
                " ".join(problems) + " Closing unused programs or freeing up space may help.",
                "warn",
            )
            return

        if any(status != MetricStatus.VALID for status in statuses):
            if any(status == MetricStatus.PERMISSION_DENIED for status in statuses):
                self._set_health_state(
                    "Almost everything looks normal",
                    "Windows did not allow access to some readings. Everything else is shown "
                    "normally below.",
                    "neutral",
                )
            else:
                self._set_health_state(
                    "Checking your PC...",
                    "Some readings are still starting up. They will appear in a moment.",
                    "neutral",
                )
            return

        self._set_health_state(
            "Everything looks normal",
            f"Your PC is running smoothly. Last checked at {local_time}.",
            "good",
        )

    def _update_cpu_card(self, snapshot: OverviewSnapshot) -> None:
        cpu = snapshot.cpu
        sample = cpu.utilization_total
        value = float(sample.value) if sample.is_valid and sample.value is not None else None
        badge_text, badge_tone = _usage_badge(value, high_label="Very busy", medium_label="Busy")
        if sample.is_valid:
            subtitle = "How busy your processor is right now."
        else:
            subtitle = _plain_unavailable_text(
                sample.status,
                "processor use",
                "Processor reading is starting up. It will appear in a moment.",
            )
        self.cpu_card.set_reading(
            value_text=format_sample(sample),
            subtitle_text=subtitle,
            status=sample.status,
            source=sample.source,
            badge_text=badge_text,
            badge_tone=badge_tone,
        )

    def _update_memory_card(self, snapshot: OverviewSnapshot) -> None:
        mem = snapshot.memory
        sample = mem.utilization_percent
        value = float(sample.value) if sample.is_valid and sample.value is not None else None
        badge_text, badge_tone = _usage_badge(
            value, high_label="Almost full", medium_label="Filling up"
        )
        if sample.is_valid:
            if (
                mem.used.is_valid
                and mem.total.is_valid
                and mem.available.is_valid
                and mem.used.value is not None
                and mem.total.value is not None
                and mem.available.value is not None
            ):
                subtitle = (
                    f"{format_bytes(mem.used.value)} used of {format_bytes(mem.total.value)}"
                    f"  ·  {format_bytes(mem.available.value)} free"
                )
            else:
                subtitle = "How much of your memory is in use right now."
        else:
            subtitle = _plain_unavailable_text(
                sample.status,
                "memory use",
                "Memory reading is starting up. It will appear in a moment.",
            )
        self.memory_card.set_reading(
            value_text=format_sample(sample),
            subtitle_text=subtitle,
            status=sample.status,
            source=sample.source,
            badge_text=badge_text,
            badge_tone=badge_tone,
        )

    def _update_disk_io_card(self, snapshot: OverviewSnapshot) -> None:
        read_s = snapshot.disk.read_bytes_per_sec
        write_s = snapshot.disk.write_bytes_per_sec
        pair_status = _combine_pair_status(read_s, write_s)
        if pair_status == MetricStatus.VALID:
            read_val = float(read_s.value) if read_s.value is not None else None
            write_val = float(write_s.value) if write_s.value is not None else None
            value_text = (
                f"Read {format_rate_bytes_per_sec(read_val)}\n"
                f"Write {format_rate_bytes_per_sec(write_val)}"
            )
            subtitle = "How fast data is being read from and written to your drives."
            badge_text, badge_tone = "Normal", "ok"
        else:
            value_text = ""
            subtitle = _plain_unavailable_text(
                pair_status,
                "disk activity",
                "Disk activity is starting up. It will appear in a moment.",
            )
            badge_text, badge_tone = None, None
        self.disk_io_card.set_reading(
            value_text=value_text,
            subtitle_text=subtitle,
            status=pair_status,
            source=read_s.source,
            badge_text=badge_text,
            badge_tone=badge_tone,
        )

    def _update_network_card(self, snapshot: OverviewSnapshot) -> None:
        up_s = snapshot.network.upload_bytes_per_sec
        down_s = snapshot.network.download_bytes_per_sec
        pair_status = _combine_pair_status(up_s, down_s)
        if pair_status == MetricStatus.VALID:
            up_val = float(up_s.value) if up_s.value is not None else None
            down_val = float(down_s.value) if down_s.value is not None else None
            value_text = (
                f"Upload {format_rate_bytes_per_sec(up_val)}\n"
                f"Download {format_rate_bytes_per_sec(down_val)}"
            )
            subtitle = "How fast data is going out (upload) and coming in (download)."
            badge_text, badge_tone = "Normal", "ok"
        else:
            value_text = ""
            subtitle = _plain_unavailable_text(
                pair_status,
                "network activity",
                "Network activity is starting up. It will appear in a moment.",
            )
            badge_text, badge_tone = None, None
        self.network_card.set_reading(
            value_text=value_text,
            subtitle_text=subtitle,
            status=pair_status,
            source=up_s.source,
            badge_text=badge_text,
            badge_tone=badge_tone,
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
