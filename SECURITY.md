# Security Policy

## Scope & Design Guarantees (MVP)

Sentinel PC is designed as a **read-only, local-first desktop monitor**:

- Runs under a standard (non-administrator) Windows user account.
- Never collects command-line arguments, environment variables, file contents,
  keystrokes, screenshots, browser history, or network packet payloads.
- Never initiates outbound network connections or sends telemetry.
- Never terminates processes, modifies Windows services, alters startup
  entries, or edits the Windows Registry.
- Logs only sanitized, allowlisted operational messages under
  `%LOCALAPPDATA%\SentinelPC\logs\` with automatic size rotation.

## Dependency & Supply-Chain Controls

- Runtime and development dependencies are pinned in `requirements.lock`
  (and `requirements-dev.lock`).
- Static analysis (`ruff`, `mypy`) and automated tests (`pytest`) run in CI.

## Reporting a Vulnerability

If you discover a security or privacy issue (such as unintended sensitive data
exposure in logs, settings parsing bugs, or unsafe privilege behavior), please
open a private security advisory or contact the repository maintainers before
public disclosure. Include reproduction steps, Windows version, and Sentinel PC
version.
