"""Reusable Qt dashboard widgets for Sentinel PC."""

from sentinel_pc.ui.widgets.disk_volumes_widget import DiskVolumesWidget
from sentinel_pc.ui.widgets.live_chart import LiveChartWidget
from sentinel_pc.ui.widgets.metric_card import MetricCard
from sentinel_pc.ui.widgets.process_table import (
    ProcessFilterProxyModel,
    ProcessTableModel,
    ProcessTableWidget,
)

__all__ = [
    "DiskVolumesWidget",
    "LiveChartWidget",
    "MetricCard",
    "ProcessFilterProxyModel",
    "ProcessTableModel",
    "ProcessTableWidget",
]
