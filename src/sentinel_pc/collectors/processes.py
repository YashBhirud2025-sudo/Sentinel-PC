"""Read-only, data-minimized process enumeration collector."""

from __future__ import annotations

from typing import Any

import psutil

from sentinel_pc.collectors.base import (
    PsutilBackend,
    UtcFn,
    map_os_exception_to_status,
    sanitize_error_details,
    utc_now,
)
from sentinel_pc.models.metrics import MetricStatus, ProcessEntry, ProcessListSnapshot

PROTECTED_PROCESS_LABEL = "<Protected / Unknown>"
_PROCESS_ATTRS = ["pid", "name", "cpu_percent", "memory_info"]


class ProcessCollector:
    """Enumerates running processes with per-process CPU normalization and safe error handling."""

    def __init__(
        self,
        backend: PsutilBackend | Any = psutil,
        utc_fn: UtcFn = utc_now,
    ) -> None:
        self._backend = backend
        self._utc_fn = utc_fn
        self._seen_pids: set[int] = set()

    def collect(self, total_memory_bytes: int | None = None) -> ProcessListSnapshot:
        """Collect one pass of running processes without querying command lines or env vars."""
        now = self._utc_fn()

        try:
            logical_cores = max(1, int(self._backend.cpu_count(logical=True) or 1))
        except Exception:
            logical_cores = 1

        if total_memory_bytes is None:
            try:
                vm = self._backend.virtual_memory()
                total_mem = int(vm.total) if int(vm.total) > 0 else None
            except Exception:
                total_mem = None
        else:
            total_mem = total_memory_bytes if total_memory_bytes > 0 else None

        entries: list[ProcessEntry] = []
        next_seen_pids: set[int] = set()
        total_seen = 0
        skipped_access_denied = 0
        skipped_gone = 0

        no_such_exc = getattr(self._backend, "NoSuchProcess", psutil.NoSuchProcess)
        access_exc = getattr(self._backend, "AccessDenied", psutil.AccessDenied)
        zombie_exc = getattr(self._backend, "ZombieProcess", psutil.ZombieProcess)

        try:
            iterator = self._backend.process_iter(_PROCESS_ATTRS)
            for proc in iterator:
                total_seen += 1
                try:
                    info: dict[str, Any] = proc.info
                    pid = int(info["pid"])
                    next_seen_pids.add(pid)

                    raw_name = info.get("name")
                    clean_name = str(raw_name).strip() if raw_name is not None else ""
                    name_unavailable = not clean_name
                    display_name = clean_name if clean_name else PROTECTED_PROCESS_LABEL

                    is_idle = pid == 0 or clean_name.lower() == "system idle process"

                    raw_cpu = info.get("cpu_percent")
                    if pid not in self._seen_pids or raw_cpu is None:
                        cpu_pct: float | None = None
                    else:
                        cpu_pct = max(0.0, min(100.0, float(raw_cpu) / logical_cores))

                    mem_info = info.get("memory_info")
                    rss_bytes = int(mem_info.rss) if mem_info is not None else None
                    if rss_bytes is not None and total_mem is not None:
                        mem_pct: float | None = max(
                            0.0, min(100.0, (rss_bytes / total_mem) * 100.0)
                        )
                    else:
                        mem_pct = None

                    entries.append(
                        ProcessEntry(
                            pid=pid,
                            name=display_name,
                            cpu_percent=cpu_pct,
                            memory_rss_bytes=rss_bytes,
                            memory_percent=mem_pct,
                            is_idle_process=is_idle,
                            name_unavailable=name_unavailable,
                        )
                    )
                except access_exc:
                    skipped_access_denied += 1
                except (no_such_exc, zombie_exc):
                    skipped_gone += 1
                except PermissionError:
                    skipped_access_denied += 1
                except OSError:
                    skipped_gone += 1
        except Exception as exc:
            return ProcessListSnapshot(
                processes=(),
                total_seen=total_seen,
                skipped_access_denied=skipped_access_denied,
                skipped_gone=skipped_gone,
                status=map_os_exception_to_status(exc),
                timestamp_utc=now,
                details=sanitize_error_details(exc),
            )

        self._seen_pids = next_seen_pids
        return ProcessListSnapshot(
            processes=tuple(entries),
            total_seen=total_seen,
            skipped_access_denied=skipped_access_denied,
            skipped_gone=skipped_gone,
            status=MetricStatus.VALID,
            timestamp_utc=now,
        )
