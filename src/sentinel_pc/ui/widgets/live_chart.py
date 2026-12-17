"""Bounded real-time PyQtGraph chart widget with plain-language labels."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget


class LiveChartWidget(QFrame):
    """Renders bounded time-series lines without plotting NaN gaps as zero."""

    def __init__(
        self,
        title: str,
        y_unit: str,
        series_specs: Sequence[tuple[str, str]],
        y_range: tuple[float, float] | None = None,
        hint: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("LiveChartCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("ChartTitle")
        self.state_label = QLabel("Starting...")
        self.state_label.setObjectName("ChartState")
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.state_label)
        layout.addLayout(header)

        self.hint_label: QLabel | None = None
        if hint:
            self.hint_label = QLabel(hint)
            self.hint_label.setObjectName("ChartHint")
            self.hint_label.setWordWrap(True)
            layout.addWidget(self.hint_label)

        self._fixed_y_range = y_range is not None
        self.plot_widget = pg.PlotWidget(background="#0B1220")
        self.plot_widget.setMinimumWidth(0)
        self.plot_widget.setFixedHeight(180)
        self.plot_widget.showGrid(x=True, y=True, alpha=0.15)
        self.plot_widget.setMouseEnabled(x=False, y=False)
        self.plot_widget.hideButtons()

        plot_item = self.plot_widget.getPlotItem()
        if plot_item is not None:
            plot_item.setLabel("left", y_unit)
            plot_item.setLabel("bottom", "Recent readings (newest on the right)")
            plot_item.getAxis("left").setTextPen("#94A3B8")
            plot_item.getAxis("bottom").setTextPen("#94A3B8")
            plot_item.addLegend(offset=(10, 10), labelTextColor="#E2E8F0")
            if y_range is not None:
                plot_item.setYRange(y_range[0], y_range[1], padding=0.04)
            else:
                plot_item.setYRange(0.0, 1.0, padding=0.05)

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
            self.state_label.setText("Waiting for readings...")
            for curve in self._curves.values():
                curve.setData([], [])
            return

        x_arr = np.asarray(x_values, dtype=float)
        # Display relative reading positions so the axis stays readable over long runs.
        x_display = x_arr - x_arr[0]
        has_any_finite = False
        max_seen = 0.0
        for name, curve in self._curves.items():
            raw_vals = series_values.get(name, ())
            if len(raw_vals) != len(x_arr):
                curve.setData([], [])
                continue
            y_arr = np.asarray(raw_vals, dtype=float)
            finite_mask = np.isfinite(y_arr)
            if np.any(finite_mask):
                has_any_finite = True
                max_seen = max(max_seen, float(np.max(y_arr[finite_mask])))
            curve.setData(x_display, y_arr, connect="finite")

        plot_item = self.plot_widget.getPlotItem()
        if plot_item is not None and not self._fixed_y_range and has_any_finite:
            upper = max(1.0, max_seen * 1.15)
            plot_item.setYRange(0.0, upper, padding=0.04)

        if has_any_finite:
            self.state_label.setText(f"Live · {len(x_arr)} readings")
        else:
            self.state_label.setText("Starting to measure...")
