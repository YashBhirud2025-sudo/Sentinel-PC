# Sentinel PC --- Security Threat Model (Release 1 MVP)

## 1. Security Boundaries & Trust Assumptions

- **Privilege model:** Runs purely as a standard (non-admin) Windows user. No
  Windows service, kernel driver, or UAC elevation path exists.
- **Network boundary:** Zero outbound connections; zero cloud telemetry.
- **Filesystem boundary:** Configuration and rotating logs are stored only
  inside `%LOCALAPPDATA%\SentinelPC\` (user profile directory protected by
  standard Windows user ACLs).

## 2. Threat Matrix (MVP Controls)

| Threat | Mitigation in Release 1 | Verification |
|---|---|---|
| Excessive privilege | Core collectors use unprivileged `psutil` APIs; `AccessDenied` on protected PIDs is recorded gracefully. | Run under standard Windows user account; test `AccessDenied` handling. |
| Sensitive data in logs | `sentinel_pc.security.redaction` strips user-profile paths, home usernames, and `cmdline`-like tokens; logging uses allowlisted operational messages only. | Unit tests in `tests/unit/test_redaction.py`. |
| Sensitive data collection | Process collector explicitly omits `cmdline`, `environ`, `open_files`, and network payloads. | Code inspection and collector attribute tests. |
| Corrupt / malicious config file | `settings.py` validates JSON schema types and clamps numeric bounds (`refresh_interval_ms`, `chart_window_seconds`); invalid files back up or reset cleanly to safe defaults. | Unit tests in `tests/unit/test_settings.py`. |
| Resource exhaustion (CPU/RAM/disk) | Central rate limiting (`>= 500 ms` overview, `>= 1000 ms` process list), bounded chart ring buffers (`maxlen`), and size-limited `RotatingFileHandler` logs (1 MiB x 3 backups). | Performance/churn tests in `tests/performance/`. |
| Unsafe destructive action | MVP contains zero process-kill, service-control, startup-edit, or registry-write code paths. | UI inspection and read-only capability scope. |
| Supply-chain compromise | Pinned dependency versions in `pyproject.toml` and `requirements.lock`; CI runs `ruff`, `mypy`, `pytest`. | Lockfile + CI checks. |
