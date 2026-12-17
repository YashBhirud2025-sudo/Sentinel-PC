"""Thread-safe background collection service using Qt signals and worker timers."""

from __future__ import annotations

import logging

import psutil
from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal, Slot

from sentinel_pc.collectors.base import utc_now
from sentinel_pc.collectors.cpu_memory import CpuMemoryCollector
from sentinel_pc.collectors.disk import DiskCollector
from sentinel_pc.collectors.network import NetworkCollector
from sentinel_pc.collectors.processes import ProcessCollector
from sentinel_pc.config.defaults import (
    DEFAULT_OVERVIEW_INTERVAL_MS,
    DEFAULT_PROCESS_INTERVAL_MS,
    MAX_OVERVIEW_INTERVAL_MS,
    MAX_PROCESS_INTERVAL_MS,
    MIN_OVERVIEW_INTERVAL_MS,
    MIN_PROCESS_INTERVAL_MS,
)
from sentinel_pc.logging_setup import LOGGER_NAME
from sentinel_pc.models.metrics import OverviewSnapshot, ProcessListSnapshot
from sentinel_pc.security.redaction import redact_text

_logger = logging.getLogger(f"{LOGGER_NAME}.collection")


def _clamp_overview_ms(interval_ms: int) -> int:
    return max(MIN_OVERVIEW_INTERVAL_MS, min(MAX_OVERVIEW_INTERVAL_MS, interval_ms))


def _clamp_process_ms(interval_ms: int) -> int:
    return max(MIN_PROCESS_INTERVAL_MS, min(MAX_PROCESS_INTERVAL_MS, interval_ms))


class CollectionWorker(QObject):
    """Runs metric collectors on a dedicated QThread without touching UI widgets."""

    overview_ready = Signal(object)
    processes_ready = Signal(object)
    worker_error = Signal(str)
    paused_changed = Signal(bool)
    stopped = Signal()

    def __init__(
        self,
        cpu_memory: CpuMemoryCollector | None = None,
        disk: DiskCollector | None = None,
        network: NetworkCollector | None = None,
        processes: ProcessCollector | None = None,
        overview_interval_ms: int = DEFAULT_OVERVIEW_INTERVAL_MS,
        process_interval_ms: int = DEFAULT_PROCESS_INTERVAL_MS,
        measure_self: bool = True,
    ) -> None:
        super().__init__()
        self._cpu_memory = cpu_memory or CpuMemoryCollector()
        self._disk = disk or DiskCollector()
        self._network = network or NetworkCollector()
        self._processes = processes or ProcessCollector()

        self._overview_interval_ms = _clamp_overview_ms(overview_interval_ms)
        self._process_interval_ms = _clamp_process_ms(process_interval_ms)
        self._measure_self = measure_self

        self._overview_timer: QTimer | None = None
        self._process_timer: QTimer | None = None
        self._paused = False
        self._running = False
        self._last_total_memory_bytes: int | None = None
        self._self_process: psutil.Process | None = None
        self._self_cpu_primed = False
        self._logical_cores = max(1, int(psutil.cpu_count(logical=True) or 1))

    @Slot()
    def start(self) -> None:
        """Initialize timers on the worker thread and perform an initial sample."""
        if self._running:
            return
        self._running = True

        self._overview_timer = QTimer(self)
        self._overview_timer.setTimerType(Qt.TimerType.CoarseTimer)
        self._overview_timer.setInterval(self._overview_interval_ms)
        self._overview_timer.timeout.connect(self._collect_overview_tick)

        self._process_timer = QTimer(self)
        self._process_timer.setTimerType(Qt.TimerType.CoarseTimer)
        self._process_timer.setInterval(self._process_interval_ms)
        self._process_timer.timeout.connect(self._collect_process_tick)

        if not self._paused:
            self._overview_timer.start()
            self._process_timer.start()
            self._collect_overview_tick()
            # Defer the first process scan slightly so initial window paint stays instantaneous.
            QTimer.singleShot(50, self._collect_process_tick_if_active)

    @Slot()
    def stop(self) -> None:
        """Stop timers safely on the worker thread and exit its event loop."""
        self._running = False
        if self._overview_timer is not None:
            self._overview_timer.stop()
        if self._process_timer is not None:
            self._process_timer.stop()
        self.stopped.emit()
        thread = QThread.currentThread()
        if thread is not None:
            thread.quit()

    @Slot(bool)
    def set_paused(self, paused: bool) -> None:
        """Pause or resume scheduled background collection."""
        if self._paused == paused:
            return
        self._paused = paused
        if paused:
            if self._overview_timer is not None:
                self._overview_timer.stop()
            if self._process_timer is not None:
                self._process_timer.stop()
        else:
            # Clear delta baselines so resuming does not average across the paused gap.
            self._cpu_memory.reset_baseline()
            self._disk.reset_baseline()
            self._network.reset_baseline()
            if self._running:
                if self._overview_timer is not None:
                    self._overview_timer.start(self._overview_interval_ms)
                if self._process_timer is not None:
                    self._process_timer.start(self._process_interval_ms)
                self._collect_overview_tick()
        self.paused_changed.emit(paused)

    @Slot(int, int)
    def set_intervals(self, overview_interval_ms: int, process_interval_ms: int) -> None:
        """Update rate-limited overview and process collection intervals."""
        self._overview_interval_ms = _clamp_overview_ms(overview_interval_ms)
        self._process_interval_ms = _clamp_process_ms(process_interval_ms)
        if self._overview_timer is not None:
            self._overview_timer.setInterval(self._overview_interval_ms)
        if self._process_timer is not None:
            self._process_timer.setInterval(self._process_interval_ms)

    @Slot()
    def refresh_now(self) -> None:
        """Perform an immediate overview and process snapshot regardless of timer state."""
        if not self._running:
            return
        self._collect_overview_tick()
        self._collect_process_tick()

    @Slot()
    def _collect_process_tick_if_active(self) -> None:
        if self._running and not self._paused:
            self._collect_process_tick()

    def _read_self_overhead(self) -> tuple[int | None, float | None]:
        if not self._measure_self:
            return None, None
        try:
            if self._self_process is None:
                self._self_process = psutil.Process()
                self._self_process.cpu_percent(interval=None)
                self._self_cpu_primed = True
                rss = int(self._self_process.memory_info().rss)
                return rss, None
            with self._self_process.oneshot():
                rss = int(self._self_process.memory_info().rss)
                raw_cpu = float(self._self_process.cpu_percent(interval=None))
            cpu_norm = (
                max(0.0, min(100.0, raw_cpu / self._logical_cores))
                if self._self_cpu_primed
                else None
            )
            return rss, cpu_norm
        except Exception:
            return None, None

    @Slot()
    def _collect_overview_tick(self) -> None:
        try:
            cpu = self._cpu_memory.collect_cpu()
            memory = self._cpu_memory.collect_memory()
            if memory.total.is_valid and memory.total.value is not None:
                self._last_total_memory_bytes = int(memory.total.value)
            disk = self._disk.collect()
            network = self._network.collect()
            self_rss, self_cpu = self._read_self_overhead()

            snapshot = OverviewSnapshot(
                cpu=cpu,
                memory=memory,
                disk=disk,
                network=network,
                self_rss_bytes=self_rss,
                self_cpu_percent=self_cpu,
                timestamp_utc=utc_now(),
            )
            self.overview_ready.emit(snapshot)
        except Exception as exc:
            msg = redact_text(f"Overview collection failed ({type(exc).__name__})")
            _logger.exception("Overview collection error: %s", msg)
            self.worker_error.emit(msg)

    @Slot()
    def _collect_process_tick(self) -> None:
        try:
            snapshot: ProcessListSnapshot = self._processes.collect(
                total_memory_bytes=self._last_total_memory_bytes
            )
            self.processes_ready.emit(snapshot)
        except Exception as exc:
            msg = redact_text(f"Process collection failed ({type(exc).__name__})")
            _logger.exception("Process collection error: %s", msg)
            self.worker_error.emit(msg)


class CollectionService(QObject):
    """Manages the CollectionWorker lifecycle on a dedicated background QThread."""

    overview_ready = Signal(object)
    processes_ready = Signal(object)
    worker_error = Signal(str)
    paused_changed = Signal(bool)

    _cmd_start = Signal()
    _cmd_stop = Signal()
    _cmd_set_paused = Signal(bool)
    _cmd_set_intervals = Signal(int, int)
    _cmd_refresh_now = Signal()

    def __init__(
        self,
        worker: CollectionWorker | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._thread = QThread(self)
        self._thread.setObjectName("SentinelCollectorThread")
        self._worker = worker if worker is not None else CollectionWorker()
        self._worker.moveToThread(self._thread)
        self._started = False

        # Inbound commands to worker (queued across thread boundary)
        self._cmd_start.connect(self._worker.start, Qt.ConnectionType.QueuedConnection)
        self._cmd_stop.connect(self._worker.stop, Qt.ConnectionType.QueuedConnection)
        self._cmd_set_paused.connect(self._worker.set_paused, Qt.ConnectionType.QueuedConnection)
        self._cmd_set_intervals.connect(
            self._worker.set_intervals, Qt.ConnectionType.QueuedConnection
        )
        self._cmd_refresh_now.connect(self._worker.refresh_now, Qt.ConnectionType.QueuedConnection)

        # Outbound immutable snapshots and errors from worker
        self._worker.overview_ready.connect(self.overview_ready, Qt.ConnectionType.QueuedConnection)
        self._worker.processes_ready.connect(
            self.processes_ready, Qt.ConnectionType.QueuedConnection
        )
        self._worker.worker_error.connect(self.worker_error, Qt.ConnectionType.QueuedConnection)
        self._worker.paused_changed.connect(self.paused_changed, Qt.ConnectionType.QueuedConnection)
        self._thread.finished.connect(self._worker.deleteLater)

    def start(self) -> None:
        """Start the background QThread and begin scheduled collection."""
        if self._started:
            return
        self._started = True
        self._thread.start()
        self._cmd_start.emit()

    def set_paused(self, paused: bool) -> None:
        """Pause or resume collection."""
        self._cmd_set_paused.emit(paused)

    def set_intervals(self, overview_interval_ms: int, process_interval_ms: int) -> None:
        """Update overview and process collection intervals."""
        self._cmd_set_intervals.emit(overview_interval_ms, process_interval_ms)

    def request_refresh(self) -> None:
        """Trigger an immediate collection pass."""
        if self._started:
            self._cmd_refresh_now.emit()

    def stop(self, timeout_ms: int = 5000) -> bool:
        """Gracefully stop collection timers and join the worker thread."""
        if not self._started:
            return True
        self._started = False
        if self._thread.isRunning():
            self._cmd_stop.emit()
            if not self._thread.wait(timeout_ms):
                self._thread.quit()
                return bool(self._thread.wait(1000))
        return True

    def is_running(self) -> bool:
        """Return True while the background thread is active."""
        return bool(self._thread.isRunning())
