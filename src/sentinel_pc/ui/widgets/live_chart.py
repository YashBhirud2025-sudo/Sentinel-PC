"""Bounded real-time PyQtGraph chart widget."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class LiveChartWidget(QFrame):
    """Renders bounded time-series lines without plotting NaN gaps as zero."""

    def __init__(
        self,
        title: str,
        y_unit: str,
        series_specs: Sequence[tuple[str, str]],
        y_range: tuple[float, float] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("LiveChartCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        header = QHBoxLayout()
        self.title_label = QLabel(title)
        self.title_label.setObjectName("ChartTitle")
        self.state_label = QLabel("Warming up...")
        self.state_label.setObjectName("ChartState")
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.state_label)
        layout.addLayout(header)

        self.plot_widget = pg.PlotWidget(background="#0B1220")
        self.plot_widget.setMinimumHeight(185)
        self.plot_widget.showGrid(x=True, y=True, alpha=0.2)
        self.plot_widget.setMouseEnabled(x=False, y=False)
        self.plot_widget.hideButtons()

        plot_item = self.plot_widget.getPlotItem()
        if plot_item is not None:
            plot_item.setLabel("left", y_unit)
            plot_item.setLabel("bottom", "Samples (recent window)")
            plot_item.getAxis("left").setTextPen("#94A3B8")
            plot_item.getAxis("bottom").setTextPen("#94A3B8")
            plot_item.addLegend(offset=(10, 10))
            if y_range is not None:
                plot_item.setYRange(y_range[0], y_range[1], padding=0.04)

        self._curves: dict[str, pg.PlotDataItem] = {}
        for label, color_hex in series_specs:
            pen = pg.mkPen(color=color_hex, width=2.2)
            curve = self.plot_widget.plot([], [], name=label, pen=pen)
            self._curves[label] = curve

        layout.addWidget(self.plot_widget)

    def update_series(
        self,
        x_values: Sequence[float],
        series_values: dict[str, Sequence[float]],
    ) -> None:
        """Update curve points using finite-only segments for NaN values."""
        if not x_values:
            self.state_label.setText("Waiting for samples...")
            for curve in self._curves.values():
                curve.setData([], [])
            return

        x_arr = np.asarray(x_values, dtype=float)
        has_any_finite = False
        for name, curve in self._curves.items():
            raw_vals = series_values.get(name, ())
            if len(raw_vals) != len(x_arr):
                curve.setData([], [])
                continue
            y_arr = np.asarray(raw_vals, dtype=float)
            if np.any(np.isfinite(y_arr)):
                has_any_finite = True
            curve.setData(x_arr, y_arr, connect="finite")

        if has_any_finite:
            self.state_label.setText(f"{len(x_arr)} samples")
        else:
            self.state_label.setText("Warming up / unavailable")
