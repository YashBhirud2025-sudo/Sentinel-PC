"""Integration tests for CollectionService background QThread execution."""

from __future__ import annotations

from datetime import UTC, datetime

from pytestqt.qtbot import QtBot
from tests.conftest import FakeMemInfo, FakeProcess, FakePsutilBackend

from sentinel_pc.collectors import (
    CpuMemoryCollector,
    DiskCollector,
    NetworkCollector,
    ProcessCollector,
)
from sentinel_pc.models.metrics import OverviewSnapshot, ProcessListSnapshot
from sentinel_pc.services.collection_service import CollectionService, CollectionWorker


def _utc_now() -> datetime:
    return datetime.now(UTC)


def test_collection_service_emits_signals_and_stops_cleanly(qtbot: QtBot) -> None:
    backend = FakePsutilBackend()
    backend.process_batches = [
        [
            FakeProcess(
                {
                    "pid": 100,
                    "name": "demo.exe",
                    "cpu_percent": 0.0,
                    "memory_info": FakeMemInfo(1024),
                }
            )
        ],
        [
            FakeProcess(
                {
                    "pid": 100,
                    "name": "demo.exe",
                    "cpu_percent": 16.0,
                    "memory_info": FakeMemInfo(2048),
                }
            )
        ],
    ]

    worker = CollectionWorker(
        cpu_memory=CpuMemoryCollector(backend=backend, utc_fn=_utc_now),
        disk=DiskCollector(backend=backend, utc_fn=_utc_now),
        network=NetworkCollector(backend=backend, utc_fn=_utc_now),
        processes=ProcessCollector(backend=backend, utc_fn=_utc_now),
        overview_interval_ms=500,
        process_interval_ms=1000,
        measure_self=False,
    )
    service = CollectionService(worker=worker)
    overviews: list[OverviewSnapshot] = []
    procs: list[ProcessListSnapshot] = []
    service.overview_ready.connect(overviews.append)
    service.processes_ready.connect(procs.append)

    try:
        service.start()
        qtbot.waitUntil(lambda: len(overviews) >= 1 and len(procs) >= 1, timeout=3000)

        assert service.is_running() is True
        assert overviews[0].memory.total.is_valid
        assert len(procs[0].processes) == 1

        with qtbot.waitSignal(service.paused_changed, timeout=2000) as sig:
            service.set_paused(True)
        assert sig.args == [True]

        with qtbot.waitSignal(service.paused_changed, timeout=2000) as sig2:
            service.set_paused(False)
        assert sig2.args == [False]

        service.request_refresh()
        qtbot.waitUntil(lambda: len(overviews) >= 3 and len(procs) >= 2, timeout=3000)
    finally:
        assert service.stop(timeout_ms=3000) is True
        assert service.is_running() is False
