"""Shared test fixtures and fake psutil objects for Sentinel PC tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class FakeNoSuchProcessError(Exception):
    """Simulated psutil.NoSuchProcess."""


class FakeAccessDeniedError(Exception):
    """Simulated psutil.AccessDenied."""


class FakeZombieProcessError(Exception):
    """Simulated psutil.ZombieProcess."""


@dataclass
class FakeCpuFreq:
    current: float
    min: float = 0.0
    max: float = 3200.0


@dataclass
class FakeVirtualMemory:
    total: int
    available: int
    used: int
    percent: float


@dataclass
class FakeDiskPartition:
    device: str
    mountpoint: str
    fstype: str
    opts: str = "rw,fixed"


@dataclass
class FakeDiskUsage:
    total: int
    used: int
    free: int
    percent: float


@dataclass
class FakeDiskIo:
    read_bytes: int
    write_bytes: int


@dataclass
class FakeNetIo:
    bytes_sent: int
    bytes_recv: int


@dataclass
class FakeMemInfo:
    rss: int


class FakeProcess:
    """Simulated psutil.Process yield object."""

    def __init__(
        self, info: dict[str, Any] | None = None, raise_exc: Exception | None = None
    ) -> None:
        self._info = info or {}
        self._raise_exc = raise_exc

    @property
    def info(self) -> dict[str, Any]:
        if self._raise_exc is not None:
            raise self._raise_exc
        return self._info


class FakePsutilBackend:
    """Configurable in-memory mock matching Sentinel PC's PsutilBackend protocol."""

    NoSuchProcess = FakeNoSuchProcessError
    AccessDenied = FakeAccessDeniedError
    ZombieProcess = FakeZombieProcessError

    def __init__(self) -> None:
        self.cpu_percent_values: list[float] = [12.5, 42.3]
        self.cpu_freq_value: Any = FakeCpuFreq(current=2400.0, min=0.0, max=3600.0)
        self.logical_cores: int | None = 8
        self.physical_cores: int | None = 4
        self.virtual_mem_value: Any = FakeVirtualMemory(
            total=16 * 1024**3,
            available=8 * 1024**3,
            used=8 * 1024**3,
            percent=50.0,
        )
        self.partitions: list[FakeDiskPartition] = [
            FakeDiskPartition(device="C:\\", mountpoint="C:\\", fstype="NTFS", opts="rw,fixed")
        ]
        self.usage_by_mount: dict[str, FakeDiskUsage | Exception] = {
            "C:\\": FakeDiskUsage(
                total=500 * 1024**3,
                used=200 * 1024**3,
                free=300 * 1024**3,
                percent=40.0,
            )
        }
        self.disk_io_sequence: list[FakeDiskIo | None] = [
            FakeDiskIo(read_bytes=1_000_000, write_bytes=500_000),
            FakeDiskIo(read_bytes=2_048_000, write_bytes=1_548_576),
        ]
        self.net_io_sequence: list[FakeNetIo | None] = [
            FakeNetIo(bytes_sent=100_000, bytes_recv=200_000),
            FakeNetIo(bytes_sent=151_200, bytes_recv=404_800),
        ]
        self.process_batches: list[list[FakeProcess]] = [[]]
        self.last_process_attrs: list[str] | None = None
        self.raise_on_cpu_percent: Exception | None = None
        self.raise_on_cpu_freq: Exception | None = None
        self.raise_on_virtual_mem: Exception | None = None
        self.raise_on_disk_io: Exception | None = None
        self.raise_on_net_io: Exception | None = None
        self.raise_on_process_iter: Exception | None = None

    def cpu_percent(self, interval: float | None = None) -> float:
        if self.raise_on_cpu_percent is not None:
            raise self.raise_on_cpu_percent
        if len(self.cpu_percent_values) > 1:
            return self.cpu_percent_values.pop(0)
        return self.cpu_percent_values[0]

    def cpu_freq(self) -> Any:
        if self.raise_on_cpu_freq is not None:
            raise self.raise_on_cpu_freq
        return self.cpu_freq_value

    def cpu_count(self, logical: bool = True) -> int | None:
        return self.logical_cores if logical else self.physical_cores

    def virtual_memory(self) -> Any:
        if self.raise_on_virtual_mem is not None:
            raise self.raise_on_virtual_mem
        return self.virtual_mem_value

    def disk_partitions(self, all: bool = False) -> list[Any]:
        return list(self.partitions)

    def disk_usage(self, path: str) -> Any:
        val = self.usage_by_mount[path]
        if isinstance(val, Exception):
            raise val
        return val

    def disk_io_counters(self) -> Any:
        if self.raise_on_disk_io is not None:
            raise self.raise_on_disk_io
        if len(self.disk_io_sequence) > 1:
            return self.disk_io_sequence.pop(0)
        return self.disk_io_sequence[0]

    def net_io_counters(self) -> Any:
        if self.raise_on_net_io is not None:
            raise self.raise_on_net_io
        if len(self.net_io_sequence) > 1:
            return self.net_io_sequence.pop(0)
        return self.net_io_sequence[0]

    def process_iter(self, attrs: list[str] | None = None) -> list[FakeProcess]:
        self.last_process_attrs = attrs
        if self.raise_on_process_iter is not None:
            raise self.raise_on_process_iter
        if len(self.process_batches) > 1:
            return self.process_batches.pop(0)
        return self.process_batches[0]
