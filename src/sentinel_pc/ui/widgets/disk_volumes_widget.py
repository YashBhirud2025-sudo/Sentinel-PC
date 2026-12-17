"""Disk volume capacity list widget, cleanly separated from Disk I/O."""

from __future__ import annotations

from collections.abc import Sequence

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
    status_label,
)


class DiskVolumesWidget(QFrame):
    """Displays per-drive disk space utilization and availability states."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DiskVolumesCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        title = QLabel("Disk Capacity (Volumes)")
        title.setObjectName("SectionTitle")
        subtitle = QLabel("Filesystem capacity is measured separately from Disk I/O throughput.")
        subtitle.setObjectName("CardSubtitle")

        self._rows_container = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_container)
        self._rows_layout.setContentsMargins(0, 4, 0, 0)
        self._rows_layout.setSpacing(8)

        self._empty_label = QLabel("Waiting for mounted disk volume scan...")
        self._empty_label.setObjectName("CardSubtitle")

        root.addWidget(title)
        root.addWidget(subtitle)
        root.addWidget(self._empty_label)
        root.addWidget(self._rows_container)

    def update_volumes(self, volumes: Sequence[DiskVolumeSnapshot]) -> None:
        """Render current volume capacity rows without leaking child widgets."""
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if not volumes:
            self._empty_label.setText("No readable disk volumes detected.")
            self._empty_label.show()
            return

        self._empty_label.hide()
        for vol in volumes:
            row = QFrame()
            row.setObjectName("DiskVolumeRow")
            row_layout = QVBoxLayout(row)
            row_layout.setContentsMargins(10, 8, 10, 8)
            row_layout.setSpacing(4)

            top = QHBoxLayout()
            label_left = QLabel(f"{vol.mountpoint}  ({vol.fstype or 'unknown'})")
            label_left.setObjectName("VolumeName")
            top.addWidget(label_left)
            top.addStretch(1)

            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)

            if vol.used_percent.is_valid and vol.used_percent.value is not None:
                pct = float(vol.used_percent.value)
                bar.setValue(round(pct))
                summary = (
                    f"{format_bytes(vol.used.value)} / {format_bytes(vol.total.value)} "
                    f"({format_bytes(vol.free.value)} free • {format_percent(pct)})"
                )
            else:
                bar.setValue(0)
                bar.setEnabled(False)
                err_state = status_label(vol.used_percent.status)
                detail = vol.used_percent.details or "Volume metrics inaccessible"
                summary = f"{err_state}: {detail}"
                if vol.used_percent.status == MetricStatus.PERMISSION_DENIED:
                    label_left.setStyleSheet("color: #FBBF24; font-weight: 600;")

            label_right = QLabel(summary)
            label_right.setObjectName("CardSubtitle")
            top.addWidget(label_right)

            row_layout.addLayout(top)
            row_layout.addWidget(bar)
            self._rows_layout.addWidget(row)
