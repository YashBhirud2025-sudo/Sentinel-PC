"""Metric summary card widget displaying value, source, and availability state."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from sentinel_pc.models.metrics import MetricStatus, status_label

_STATUS_COLORS = {
    MetricStatus.VALID: ("#34D399", "#064E3B"),
    MetricStatus.UNAVAILABLE: ("#94A3B8", "#1E293B"),
    MetricStatus.PERMISSION_DENIED: ("#FBBF24", "#451A03"),
    MetricStatus.ERROR: ("#F87171", "#450A0A"),
}


class MetricCard(QFrame):
    """Displays one overview metric group with explicit availability state."""

    def __init__(
        self,
        title: str,
        accent_color: str = "#38BDF8",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MetricCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._accent_color = accent_color

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        self.status_badge = QLabel("Loading")
        self.status_badge.setObjectName("StatusBadge")
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.status_badge)

        self.value_label = QLabel("Loading...")
        self.value_label.setObjectName("CardValue")
        self.value_label.setStyleSheet(f"color: {accent_color}; font-size: 24px; font-weight: 700;")

        self.subtitle_label = QLabel("Waiting for initial sample")
        self.subtitle_label.setObjectName("CardSubtitle")
        self.subtitle_label.setWordWrap(True)

        self.source_label = QLabel("Source: pending")
        self.source_label.setObjectName("CardSource")

        layout.addLayout(header)
        layout.addWidget(self.value_label)
        layout.addWidget(self.subtitle_label)
        layout.addStretch(1)
        layout.addWidget(self.source_label)

        self.set_loading()

    def set_loading(self) -> None:
        """Render initial loading state prior to first snapshot."""
        self.value_label.setText("Loading...")
        self.value_label.setStyleSheet("color: #94A3B8; font-size: 22px; font-weight: 600;")
        self.subtitle_label.setText("Waiting for collector baseline...")
        self.source_label.setText("Source: initializing")
        self._apply_badge("Loading", "#94A3B8", "#1E293B")

    def set_reading(
        self,
        value_text: str,
        subtitle_text: str,
        status: MetricStatus,
        source: str,
        details: str | None = None,
    ) -> None:
        """Update card labels with verified reading or explicit non-valid state."""
        if status == MetricStatus.VALID:
            self.value_label.setText(value_text)
            self.value_label.setStyleSheet(
                f"color: {self._accent_color}; font-size: 24px; font-weight: 700;"
            )
            badge_text = "Live"
        else:
            self.value_label.setText(status_label(status))
            self.value_label.setStyleSheet("color: #94A3B8; font-size: 21px; font-weight: 600;")
            badge_text = status_label(status)

        subtitle = subtitle_text
        if status != MetricStatus.VALID and details:
            subtitle = details if not subtitle_text else f"{subtitle_text} • {details}"
        self.subtitle_label.setText(subtitle)
        self.source_label.setText(f"Source: {source}")

        fg, bg = _STATUS_COLORS[status]
        self._apply_badge(badge_text, fg, bg)

    def _apply_badge(self, text: str, fg: str, bg: str) -> None:
        self.status_badge.setText(text)
        self.status_badge.setStyleSheet(
            f"color: {fg}; background-color: {bg}; border: 1px solid {fg}; "
            "border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )
