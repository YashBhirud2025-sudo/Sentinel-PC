# ADR 0001: Local-First, Read-Only Monitoring Scope for MVP (Release 1)

- **Date:** 2026-12-17
- **Status:** Accepted
- **Scope:** Release 0 and Release 1 (MVP)

## Context

Sentinel PC aims to help Windows users understand system load, resource trends,
and slowdowns without adding overhead, requiring elevated privileges, or
performing risky system changes. Section 15 of the engineering plan identifies
explicit baseline decisions that must be recorded before full implementation.

## Decisions

1. **Read-only by default (no destructive controls in MVP):**
   - Release 1 collects and displays CPU, memory, disk capacity, disk I/O,
     total network throughput, and process resource usage only.
   - Process termination, service control, startup modification, registry
     edits, and power-plan changes are explicitly excluded.

2. **Local-first with zero telemetry or cloud accounts:**
   - All metric collection, configuration, and logging remain on the local
     machine under `%LOCALAPPDATA%\SentinelPC\`.
   - Zero outbound network connections are initiated by the application.

3. **Standard-user (non-admin) execution:**
   - All core collectors rely on standard Windows user APIs via `psutil`
     and must gracefully degrade (`unavailable` / `permission_denied`) when
     protected OS/kernel processes or restricted volumes deny access.
   - The application never prompts for UAC elevation or installs a Windows
     service.

4. **Target platform and Python baseline:**
   - Target OS: Windows 10 and Windows 11 (64-bit).
   - Reference validation host: Windows 11 Home Single Language 64-bit
     (Build 26300), AMD Ryzen 7 170 (8C/16T), 16 GiB RAM.
   - Python baseline: `>=3.12` (64-bit), validated locally on Python 3.14.6.

5. **Minimal dependency stack:**
   - Runtime dependencies are restricted to `PySide6`, `psutil`, `pyqtgraph`,
     and its required numeric dependency `numpy`.
   - `pydantic` is omitted in MVP in favor of standard-library `dataclasses`
     with explicit validation to keep startup footprint and dependency surface
     small.
   - GPU (`nvidia-ml-py`) and sensor (`LibreHardwareMonitor`) integrations
     are deferred until Release 3 per the release gate policy.

6. **Per-process CPU normalization:**
   - `psutil.Process.cpu_percent()` returns unnormalized percentages summed
     across logical processors (0% to `100 * logical_cores`%).
   - Sentinel PC normalizes per-process CPU% by logical processor count
     (0–100% of total CPU capacity, matching Windows Task Manager) and labels
     `System Idle Process` (PID 0) cleanly without conflating idle cycles
     with active workload.

## Consequences

- Safe to run continuously on standard user accounts without risk of system
  instability.
- Some protected Windows processes (e.g., `System` or kernel/PPL processes)
  may report partial metadata or `AccessDenied`; the UI explicitly tracks
  skipped/restricted counts rather than hiding gaps or fabricating zeros.
- Future phases (SQLite history in Release 2, GPU/sensors in Release 3) can
  plug into the existing `MetricSample` and `CollectionService` architecture
  without rewriting the UI layer.
