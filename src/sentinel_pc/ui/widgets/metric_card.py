"""Metric summary card widget with plain-language values and availability states."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from sentinel_pc.models.metrics import MetricStatus, status_label

_BADGE_TONES = {
    "ok": ("#34D399", "#064E3B"),
    "warn": ("#FBBF24", "#451A03"),
    "bad": ("#F87171", "#450A0A"),
    "neutral": ("#94A3B8", "#1E293B"),
}

_STATUS_BADGE_DEFAULTS = {
    MetricStatus.UNAVAILABLE: ("Starting", "neutral"),
    MetricStatus.PERMISSION_DENIED: ("Access needed", "warn"),
    MetricStatus.ERROR: ("Problem", "bad"),
}


class MetricCard(QFrame):
    """Displays one overview metric group with explicit availability state."""

    def __init__(
        self,
        title: str,
        accent_color: str = "#38BDF8",
        value_font_size: int = 24,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MetricCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        # Ignored horizontal policy lets the grid divide space evenly and keeps
        # the dashboard usable at the minimum window width without clipping.
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self._accent_color = accent_color
        self._value_font_size = value_font_size

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setWordWrap(True)
        self.status_badge = QLabel("Starting")
        self.status_badge.setObjectName("StatusBadge")
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.title_label, stretch=1)
        header.addWidget(self.status_badge, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        self.value_label = QLabel("Checking...")
        self.value_label.setObjectName("CardValue")
        self.value_label.setWordWrap(True)
        self.value_label.setStyleSheet("color: #94A3B8; font-size: 20px; font-weight: 600;")

        self.subtitle_label = QLabel("Gathering your first reading...")
        self.subtitle_label.setObjectName("CardSubtitle")
        self.subtitle_label.setWordWrap(True)

        # Source metadata is kept for compatibility/diagnostics but hidden from the simple view.
        self.source_label = QLabel("Source: pending")
        self.source_label.setObjectName("CardSource")
        self.source_label.hide()

        layout.addWidget(self.value_label)
        layout.addWidget(self.subtitle_label)
        layout.addStretch(1)

        self.set_loading()

    def _value_style(self, color: str, size: int) -> str:
        return f"color: {color}; font-size: {size}px; font-weight: 700;"

    def set_loading(self) -> None:
        """Render initial checking state prior to first snapshot."""
        self.value_label.setText("Checking...")
        self.value_label.setStyleSheet(self._value_style("#94A3B8", self._value_font_size - 2))
        self.subtitle_label.setText("Gathering your first reading...")
        self.source_label.setText("Source: initializing")
        self._apply_badge("Starting", "neutral")

    def set_reading(
        self,
        value_text: str,
        subtitle_text: str,
        status: MetricStatus,
        source: str,
        details: str | None = None,
        badge_text: str | None = None,
        badge_tone: str | None = None,
    ) -> None:
        """Update card labels with a verified reading or explicit non-valid state."""
        if status == MetricStatus.VALID:
            self.value_label.setText(value_text)
            self.value_label.setStyleSheet(
                self._value_style(self._accent_color, self._value_font_size)
            )
            resolved_badge = badge_text or "Normal"
            resolved_tone = badge_tone or "ok"
        else:
            self.value_label.setText(status_label(status))
            self.value_label.setStyleSheet(self._value_style("#94A3B8", self._value_font_size - 3))
            default_badge, default_tone = _STATUS_BADGE_DEFAULTS[status]
            resolved_badge = badge_text or default_badge
            resolved_tone = badge_tone or default_tone

        subtitle = subtitle_text
        if not subtitle and status != MetricStatus.VALID and details:
            subtitle = details
        self.subtitle_label.setText(subtitle)
        self.source_label.setText(f"Source: {source}")
        self._apply_badge(resolved_badge, resolved_tone)

    def _apply_badge(self, text: str, tone: str) -> None:
        fg, bg = _BADGE_TONES.get(tone, _BADGE_TONES["neutral"])
        self.status_badge.setText(text)
        self.status_badge.setStyleSheet(
            f"color: {fg}; background-color: {bg}; border: 1px solid {fg}; "
            "border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )
