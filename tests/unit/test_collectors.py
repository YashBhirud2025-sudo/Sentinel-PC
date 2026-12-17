"""Unit tests for CPU, memory, disk, network, and process collectors."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from tests.conftest import (
    FakeAccessDeniedError,
    FakeCpuFreq,
    FakeDiskIo,
    FakeDiskPartition,
    FakeMemInfo,
    FakeNetIo,
    FakeNoSuchProcessError,
    FakeProcess,
    FakePsutilBackend,
    FakeZombieProcessError,
)

from sentinel_pc.collectors import (
    CpuMemoryCollector,
    DiskCollector,
    NetworkCollector,
    ProcessCollector,
)
from sentinel_pc.models.metrics import MetricStatus


def _fixed_utc() -> datetime:
    return datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, times: list[float]) -> None:
        self._times = list(times)

    def __call__(self) -> float:
        if len(self._times) > 1:
            return self._times.pop(0)
        return self._times[0]


def test_cpu_memory_warmup_and_unavailable_states() -> None:
    backend = FakePsutilBackend()
    backend.cpu_percent_values = [0.0, 37.5]
    collector = CpuMemoryCollector(backend=backend, utc_fn=_fixed_utc)

    first = collector.collect_cpu()
    assert first.utilization_total.status == MetricStatus.UNAVAILABLE
    assert first.utilization_total.value is None

    second = collector.collect_cpu()
    assert second.utilization_total.status == MetricStatus.VALID
    assert second.utilization_total.value == pytest.approx(37.5)
    assert second.frequency_current.value == pytest.approx(2400.0)
    assert second.logical_cores.value == 8
    assert second.physical_cores.value == 4

    backend.cpu_freq_value = FakeCpuFreq(current=0.0)
    freq_zero = collector.collect_cpu()
    assert freq_zero.frequency_current.status == MetricStatus.UNAVAILABLE
    assert freq_zero.frequency_current.value is None

    backend.raise_on_virtual_mem = PermissionError("denied")
    mem_err = collector.collect_memory()
    assert mem_err.utilization_percent.status == MetricStatus.PERMISSION_DENIED
    assert mem_err.total.value is None


def test_disk_collector_separates_capacity_and_handles_counter_reset() -> None:
    backend = FakePsutilBackend()
    backend.partitions = [
        FakeDiskPartition(device="C:\\", mountpoint="C:\\", fstype="NTFS", opts="rw,fixed"),
        FakeDiskPartition(device="D:\\", mountpoint="D:\\", fstype="", opts="cdrom"),
        FakeDiskPartition(device="E:\\", mountpoint="E:\\", fstype="NTFS", opts="rw,fixed"),
    ]
    backend.usage_by_mount["E:\\"] = PermissionError("Access denied")
    backend.disk_io_sequence = [
        FakeDiskIo(read_bytes=1_000_000, write_bytes=500_000),
        FakeDiskIo(read_bytes=2_000_000, write_bytes=1_500_000),
        FakeDiskIo(read_bytes=100, write_bytes=50),  # counter reset
    ]
    clock = FakeClock([10.0, 12.0, 14.0])
    collector = DiskCollector(backend=backend, clock_fn=clock, utc_fn=_fixed_utc)

    snap1 = collector.collect()
    assert len(snap1.volumes) == 2
    assert snap1.volumes[0].mountpoint == "C:\\"
    assert snap1.volumes[0].used_percent.value == pytest.approx(40.0)
    assert snap1.volumes[1].mountpoint == "E:\\"
    assert snap1.volumes[1].used_percent.status == MetricStatus.PERMISSION_DENIED
    assert snap1.volumes[1].used_percent.value is None
    assert snap1.read_bytes_per_sec.status == MetricStatus.UNAVAILABLE

    snap2 = collector.collect()
    assert snap2.read_bytes_per_sec.status == MetricStatus.VALID
    assert snap2.read_bytes_per_sec.value == pytest.approx(500_000.0)
    assert snap2.write_bytes_per_sec.value == pytest.approx(500_000.0)

    snap3 = collector.collect()
    assert snap3.read_bytes_per_sec.status == MetricStatus.UNAVAILABLE
    assert snap3.read_bytes_per_sec.value is None


def test_network_collector_warmup_sleep_gap_and_none_counters() -> None:
    backend = FakePsutilBackend()
    backend.net_io_sequence = [
        FakeNetIo(bytes_sent=1000, bytes_recv=2000),
        FakeNetIo(bytes_sent=3000, bytes_recv=6000),
        FakeNetIo(bytes_sent=9000, bytes_recv=12000),  # after > 30s sleep gap
        None,
    ]
    clock = FakeClock([1.0, 3.0, 45.0, 46.0])
    collector = NetworkCollector(backend=backend, clock_fn=clock, utc_fn=_fixed_utc)

    s1 = collector.collect()
    assert s1.upload_bytes_per_sec.status == MetricStatus.UNAVAILABLE
    assert s1.download_bytes_per_sec.value is None

    s2 = collector.collect()
    assert s2.upload_bytes_per_sec.status == MetricStatus.VALID
    assert s2.upload_bytes_per_sec.value == pytest.approx(1000.0)
    assert s2.download_bytes_per_sec.value == pytest.approx(2000.0)

    s3 = collector.collect()
    assert s3.upload_bytes_per_sec.status == MetricStatus.UNAVAILABLE
    assert "sleep" in (s3.upload_bytes_per_sec.details or "").lower()

    s4 = collector.collect()
    assert s4.upload_bytes_per_sec.status == MetricStatus.UNAVAILABLE


def test_process_collector_normalization_and_error_handling() -> None:
    backend = FakePsutilBackend()
    backend.logical_cores = 8
    backend.virtual_mem_value.total = 10_000_000
    backend.process_batches = [
        [
            FakeProcess(
                {"pid": 0, "name": "System Idle Process", "cpu_percent": 720.0, "memory_info": None}
            ),
            FakeProcess({"pid": 236, "name": "", "cpu_percent": 0.0, "memory_info": None}),
            FakeProcess(
                {
                    "pid": 1234,
                    "name": "python.exe",
                    "cpu_percent": 0.0,
                    "memory_info": FakeMemInfo(1_000_000),
                }
            ),
            FakeProcess(raise_exc=FakeAccessDeniedError("denied")),
            FakeProcess(raise_exc=FakeNoSuchProcessError("gone")),
            FakeProcess(raise_exc=FakeZombieProcessError("zombie")),
        ],
        [
            FakeProcess(
                {"pid": 0, "name": "System Idle Process", "cpu_percent": 700.0, "memory_info": None}
            ),
            FakeProcess({"pid": 236, "name": "", "cpu_percent": 8.0, "memory_info": None}),
            FakeProcess(
                {
                    "pid": 1234,
                    "name": "python.exe",
                    "cpu_percent": 160.0,
                    "memory_info": FakeMemInfo(2_500_000),
                }
            ),
        ],
    ]

    collector = ProcessCollector(backend=backend, utc_fn=_fixed_utc)

    first = collector.collect()
    assert backend.last_process_attrs is not None
    assert "cmdline" not in backend.last_process_attrs
    assert "environ" not in backend.last_process_attrs
    assert first.status == MetricStatus.VALID
    assert first.skipped_access_denied == 1
    assert first.skipped_gone == 2
    assert len(first.processes) == 3
    assert all(p.cpu_percent is None for p in first.processes)
    assert first.processes[0].is_idle_process is True
    assert first.processes[1].name == "<Protected / Unknown>"
    assert first.processes[1].name_unavailable is True

    second = collector.collect()
    by_pid = {p.pid: p for p in second.processes}
    assert by_pid[1234].cpu_percent == pytest.approx(20.0)  # 160.0 / 8 logical cores
    assert by_pid[1234].memory_rss_bytes == 2_500_000
    assert by_pid[1234].memory_percent == pytest.approx(25.0)
