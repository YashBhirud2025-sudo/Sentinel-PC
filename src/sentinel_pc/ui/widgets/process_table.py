"""Searchable, sortable, read-only process table widget."""

from __future__ import annotations

from typing import Any, override

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from sentinel_pc.models.metrics import (
    MetricStatus,
    ProcessEntry,
    ProcessListSnapshot,
    format_bytes,
    format_percent,
)

_COLUMNS = ("ID", "Program / Process", "CPU use", "Memory used", "Memory share")


class ProcessTableModel(QAbstractTableModel):
    """Lightweight table model backing the process list without widget churn."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[ProcessEntry] = []
        self._sort_column: int = 2
        self._sort_order: Qt.SortOrder = Qt.SortOrder.DescendingOrder

    @override
    def rowCount(
        self,
        parent: QModelIndex | QPersistentModelIndex = QModelIndex(),  # noqa: B008
    ) -> int:
        if parent.isValid():
            return 0
        return len(self._rows)

    @override
    def columnCount(
        self,
        parent: QModelIndex | QPersistentModelIndex = QModelIndex(),  # noqa: B008
    ) -> int:
        if parent.isValid():
            return 0
        return len(_COLUMNS)

    @override
    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
            and 0 <= section < len(_COLUMNS)
        ):
            return _COLUMNS[section]
        return None

    @override
    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if not index.isValid():
            return None
        row = index.row()
        col = index.column()
        if not (0 <= row < len(self._rows)):
            return None

        entry = self._rows[row]

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return str(entry.pid)
            if col == 1:
                return entry.name
            if col == 2:
                return format_percent(entry.cpu_percent, decimals=1, unavailable_text="—")
            if col == 3:
                return format_bytes(entry.memory_rss_bytes, unavailable_text="—")
            if col == 4:
                return format_percent(entry.memory_percent, decimals=1, unavailable_text="—")

        if role == Qt.ItemDataRole.TextAlignmentRole:
            if col in (0, 2, 3, 4):
                return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        if role == Qt.ItemDataRole.ToolTipRole:
            if entry.is_idle_process:
                return "Not a real program — it shows how much time your processor is idle."
            if entry.name_unavailable:
                return "Windows hides the name of this protected system program."
            if entry.cpu_percent is None:
                return "Still measuring how much of the processor this program is using."
            return f"{entry.name} (ID {entry.pid})"

        return None

    def entry_at(self, row: int) -> ProcessEntry | None:
        """Return the ProcessEntry at the given model row."""
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None

    def _apply_sort_in_place(self) -> None:
        col = self._sort_column
        reverse = self._sort_order == Qt.SortOrder.DescendingOrder

        def sort_key(entry: ProcessEntry) -> tuple[int, Any]:
            if col == 0:
                return (0, entry.pid)
            if col == 1:
                return (0, entry.name.lower())
            val: float | int | None
            if col == 2:
                val = entry.cpu_percent
            elif col == 3:
                val = entry.memory_rss_bytes
            else:
                val = entry.memory_percent
            if val is None:
                # Keep unavailable metrics at the bottom in both sort directions.
                return (0 if reverse else 1, 0.0)
            return (1 if reverse else 0, val)

        self._rows.sort(key=sort_key, reverse=reverse)

    @override
    def sort(
        self,
        column: int,
        order: Qt.SortOrder = Qt.SortOrder.AscendingOrder,
    ) -> None:
        """Sort process rows in C-speed Timsort rather than per-comparison proxy callbacks."""
        self._sort_column = column
        self._sort_order = order
        self.layoutAboutToBeChanged.emit()
        self._apply_sort_in_place()
        self.layoutChanged.emit()

    def update_entries(self, entries: tuple[ProcessEntry, ...]) -> None:
        """Replace current rows cleanly in one model reset."""
        self.beginResetModel()
        self._rows = list(entries)
        self._apply_sort_in_place()
        self.endResetModel()


class ProcessFilterProxyModel(QSortFilterProxyModel):
    """Non-blocking filter proxy delegating sorting to ProcessTableModel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._search_text = ""
        self._show_idle = False

    def set_search_text(self, text: str) -> None:
        """Filter visible processes by executable name or PID substring."""
        normalized = text.strip().lower()
        if normalized == self._search_text:
            return
        self.beginFilterChange()
        self._search_text = normalized
        self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    def set_show_idle(self, show_idle: bool) -> None:
        """Toggle visibility of System Idle Process (PID 0)."""
        if show_idle == self._show_idle:
            return
        self.beginFilterChange()
        self._show_idle = show_idle
        self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    @override
    def sort(
        self,
        column: int,
        order: Qt.SortOrder = Qt.SortOrder.AscendingOrder,
    ) -> None:
        model = self.sourceModel()
        if isinstance(model, ProcessTableModel):
            model.sort(column, order)
        else:
            super().sort(column, order)

    @override
    def filterAcceptsRow(
        self,
        source_row: int,
        source_parent: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        model = self.sourceModel()
        if not isinstance(model, ProcessTableModel):
            return True
        entry = model.entry_at(source_row)
        if entry is None:
            return False
        if not self._show_idle and entry.is_idle_process:
            return False
        if self._search_text:
            return self._search_text in entry.name.lower() or self._search_text in str(entry.pid)
        return True


class ProcessTableWidget(QWidget):
    """Read-only process table with instant search, sorting, and coverage reporting."""

    def __init__(self, show_idle_default: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ProcessTableWidget")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        controls = QHBoxLayout()
        controls.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("ProcessSearchInput")
        self.search_input.setPlaceholderText("Search programs by name or ID...")
        self.search_input.setClearButtonEnabled(True)

        # Kept for compatibility and exposed from Settings & Help under an
        # "advanced" option instead of cluttering the main program list.
        self.show_idle_checkbox = QCheckBox("Show the hidden Windows System Idle entry", self)
        self.show_idle_checkbox.setObjectName("ShowIdleCheckbox")
        self.show_idle_checkbox.setChecked(show_idle_default)
        self.show_idle_checkbox.hide()

        self.helper_label = QLabel(
            "These are the programs and background services running on your PC. "
            "Higher numbers mean a program is using more of your PC."
        )
        self.helper_label.setObjectName("ProcessHelperLabel")
        self.helper_label.setWordWrap(True)

        self.summary_label = QLabel("Loading programs...")
        self.summary_label.setObjectName("ProcessSummaryLabel")

        controls.addWidget(self.search_input, stretch=2)
        controls.addStretch(1)
        controls.addWidget(self.summary_label)

        self.table_model = ProcessTableModel(self)
        self.proxy_model = ProcessFilterProxyModel(self)
        self.proxy_model.setSourceModel(self.table_model)
        self.proxy_model.set_show_idle(show_idle_default)

        self.table_view = QTableView()
        self.table_view.setObjectName("ProcessTableView")
        self.table_view.setModel(self.proxy_model)
        self.table_view.setSortingEnabled(True)
        self.table_view.sortByColumn(2, Qt.SortOrder.DescendingOrder)
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_view.verticalHeader().setVisible(False)

        header = self.table_view.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        self.table_view.setColumnWidth(0, 80)
        self.table_view.setColumnWidth(2, 95)
        self.table_view.setColumnWidth(3, 125)
        self.table_view.setColumnWidth(4, 95)

        self.search_input.textChanged.connect(self._on_filter_changed)
        self.show_idle_checkbox.toggled.connect(self._on_idle_toggled)

        layout.addLayout(controls)
        layout.addWidget(self.helper_label)
        layout.addWidget(self.table_view, stretch=1)

        self._last_snapshot: ProcessListSnapshot | None = None

    def _on_filter_changed(self, text: str) -> None:
        self.proxy_model.set_search_text(text)
        self._refresh_summary_label()

    def _on_idle_toggled(self, checked: bool) -> None:
        self.proxy_model.set_show_idle(checked)
        self._refresh_summary_label()

    def _selected_pid(self) -> int | None:
        sel = self.table_view.selectionModel()
        if sel is None:
            return None
        rows = sel.selectedRows()
        if not rows:
            return None
        src_idx = self.proxy_model.mapToSource(rows[0])
        entry = self.table_model.entry_at(src_idx.row())
        return entry.pid if entry is not None else None

    def _restore_selected_pid(self, pid: int | None) -> None:
        if pid is None:
            return
        for row in range(self.proxy_model.rowCount()):
            proxy_idx = self.proxy_model.index(row, 0)
            src_idx = self.proxy_model.mapToSource(proxy_idx)
            entry = self.table_model.entry_at(src_idx.row())
            if entry is not None and entry.pid == pid:
                self.table_view.selectRow(row)
                break

    def update_snapshot(self, snapshot: ProcessListSnapshot) -> None:
        """Apply a new immutable process snapshot while keeping selection and sort."""
        selected_pid = self._selected_pid()
        self._last_snapshot = snapshot
        self.table_model.update_entries(snapshot.processes)
        self._restore_selected_pid(selected_pid)
        self._refresh_summary_label()

    def _refresh_summary_label(self) -> None:
        if self._last_snapshot is None:
            self.summary_label.setText("Loading programs...")
            return
        snap = self._last_snapshot
        if snap.status != MetricStatus.VALID:
            if snap.status == MetricStatus.PERMISSION_DENIED:
                message = "Windows did not allow reading the list of programs."
            elif snap.status == MetricStatus.ERROR:
                message = "Something went wrong while reading the list of programs."
            else:
                message = "The list of programs is not available right now."
            self.summary_label.setText(message)
            return

        visible = self.proxy_model.rowCount()
        total_collected = len(snap.processes)
        parts = [f"Showing {visible} of {total_collected} programs"]
        if snap.skipped_access_denied > 0:
            parts.append(f"{snap.skipped_access_denied} protected by Windows")
        if snap.skipped_gone > 0:
            parts.append(f"{snap.skipped_gone} closed while checking")
        self.summary_label.setText("  ·  ".join(parts))
