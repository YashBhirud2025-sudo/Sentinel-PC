"""Disk volume capacity list widget, cleanly separated from Disk I/O."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from sentinel_pc.models.metrics import (
    DiskVolumeSnapshot,
    MetricStatus,
    format_bytes,
    format_percent,
)


def _drive_display_name(mountpoint: str, device: str) -> str:
    """Return a friendly drive name such as 'Drive C:' for Windows mount points."""
    mp = mountpoint.strip()
    if len(mp) >= 2 and mp[1] == ":":
        return f"Drive {mp[:2].upper()}"
    if mp:
        return mp
    return device or "Drive"


def _plain_space_message(status: MetricStatus) -> str:
    if status == MetricStatus.PERMISSION_DENIED:
        return "Windows did not allow access to this drive's space."
    if status == MetricStatus.ERROR:
        return "Could not read the free space on this drive."
    return "Space information is starting up..."


def _bar_style(color: str) -> str:
    return (
        "QProgressBar { background-color: #1E293B; border-radius: 4px; } "
        f"QProgressBar::chunk {{ background-color: {color}; border-radius: 4px; }}"
    )


@dataclass(slots=True)
class _VolumeRowWidgets:
    container: QFrame
    name_label: QLabel
    summary_label: QLabel
    bar: QProgressBar


class DiskVolumesWidget(QFrame):
    """Displays per-drive disk space in plain language with availability states."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DiskVolumesCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(6)

        title = QLabel("Storage (disk space)")
        title.setObjectName("SectionTitle")
        subtitle = QLabel("How much space is used and how much is free on each drive.")
        subtitle.setObjectName("CardSubtitle")
        subtitle.setWordWrap(True)

        self._rows_container = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_container)
        self._rows_layout.setContentsMargins(0, 4, 0, 0)
        self._rows_layout.setSpacing(8)

        self._empty_label = QLabel("Looking for your drives...")
        self._empty_label.setObjectName("CardSubtitle")

        root.addWidget(title)
        root.addWidget(subtitle)
        root.addWidget(self._empty_label)
        root.addWidget(self._rows_container)

        self._rows: list[_VolumeRowWidgets] = []
        self._row_keys: tuple[str, ...] = ()

    def _build_row(self) -> _VolumeRowWidgets:
        container = QFrame()
        container.setObjectName("DiskVolumeRow")
        row_layout = QVBoxLayout(container)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(10)
        name_label = QLabel("")
        name_label.setObjectName("VolumeName")
        top.addWidget(name_label)
        top.addStretch(1)
        summary_label = QLabel("")
        summary_label.setObjectName("CardSubtitle")
        summary_label.setWordWrap(True)
        top.addWidget(summary_label)

        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setFixedHeight(8)

        row_layout.addLayout(top)
        row_layout.addWidget(bar)
        return _VolumeRowWidgets(
            container=container,
            name_label=name_label,
            summary_label=summary_label,
            bar=bar,
        )

    def _clear_rows(self) -> None:
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._rows.clear()
        self._row_keys = ()

    def _ensure_rows(self, keys: tuple[str, ...]) -> None:
        if keys == self._row_keys:
            return
        self._clear_rows()
        for _ in keys:
            row = self._build_row()
            self._rows.append(row)
            self._rows_layout.addWidget(row.container)
        self._row_keys = keys

    def update_volumes(self, volumes: Sequence[DiskVolumeSnapshot]) -> None:
        """Render current drive space without rebuilding rows on every refresh."""
        if not volumes:
            self._clear_rows()
            self._empty_label.setText("No drives were found.")
            self._empty_label.show()
            return

        self._empty_label.hide()
        keys = tuple(f"{vol.device}|{vol.mountpoint}" for vol in volumes)
        self._ensure_rows(keys)

        for row, vol in zip(self._rows, volumes, strict=True):
            row.name_label.setText(_drive_display_name(vol.mountpoint, vol.device))
            if vol.used_percent.is_valid and vol.used_percent.value is not None:
                pct = float(vol.used_percent.value)
                row.bar.setEnabled(True)
                row.bar.setValue(round(pct))
                summary = (
                    f"{format_bytes(vol.free.value)} free of {format_bytes(vol.total.value)}"
                    f"  ·  {format_percent(pct)} used"
                )
                if pct >= 90.0:
                    row.name_label.setStyleSheet("color: #F87171; font-weight: 600;")
                    row.bar.setStyleSheet(_bar_style("#EF4444"))
                    summary += "  ·  Almost full"
                elif pct >= 75.0:
                    row.name_label.setStyleSheet("color: #FBBF24; font-weight: 600;")
                    row.bar.setStyleSheet(_bar_style("#F59E0B"))
                    summary += "  ·  Getting full"
                else:
                    row.name_label.setStyleSheet("color: #E2E8F0; font-weight: 600;")
                    row.bar.setStyleSheet(_bar_style("#22C55E"))
            else:
                row.bar.setEnabled(False)
                row.bar.setValue(0)
                row.bar.setStyleSheet(_bar_style("#64748B"))
                if vol.used_percent.status == MetricStatus.PERMISSION_DENIED:
                    row.name_label.setStyleSheet("color: #FBBF24; font-weight: 600;")
                else:
                    row.name_label.setStyleSheet("color: #E2E8F0; font-weight: 600;")
                summary = _plain_space_message(vol.used_percent.status)
            row.summary_label.setText(summary)
