"""Privacy-safe redaction helpers for logs and diagnostic details."""

from __future__ import annotations

import getpass
import os
import re
from pathlib import Path

_MAX_LOG_TEXT_LEN = 300

_WINDOWS_USER_PATH_RE = re.compile(r"(?i)([A-Z]:\\Users\\)([^\\\s\"']+)")
_POSIX_USER_PATH_RE = re.compile(r"(/home/|/Users/)([^/\s\"']+)")
_CLI_SECRET_RE = re.compile(
    r"(?i)(--?(?:token|password|passwd|secret|api[-_]?key|auth)\s*[= ]\s*)([^\s\"']+)"
)
_BEARER_RE = re.compile(r"(?i)(Bearer\s+)([A-Za-z0-9\-._~+/]+=*)")


def redact_text(text: str) -> str:
    """Sanitize operational strings so user paths and secrets never reach logs."""
    if not text:
        return ""

    sanitized = text.replace("\r", " ").replace("\n", " ").strip()

    try:
        home_str = str(Path.home())
        if home_str and len(home_str) > 3:
            sanitized = sanitized.replace(home_str, "<USER_HOME>")
            sanitized = sanitized.replace(home_str.replace("\\", "/"), "<USER_HOME>")
    except OSError:
        pass

    sanitized = _WINDOWS_USER_PATH_RE.sub(r"\1<USER>", sanitized)
    sanitized = _POSIX_USER_PATH_RE.sub(r"\1<USER>", sanitized)
    sanitized = _CLI_SECRET_RE.sub(r"\1<REDACTED>", sanitized)
    sanitized = _BEARER_RE.sub(r"\1<REDACTED>", sanitized)

    for env_key in ("USERNAME", "USER"):
        username = os.environ.get(env_key, "").strip()
        if len(username) >= 3:
            sanitized = re.sub(
                rf"(?<![A-Za-z0-9_]){re.escape(username)}(?![A-Za-z0-9_])",
                "<USER>",
                sanitized,
                flags=re.IGNORECASE,
            )

    try:
        current_user = getpass.getuser().strip()
        if len(current_user) >= 3:
            sanitized = re.sub(
                rf"(?<![A-Za-z0-9_]){re.escape(current_user)}(?![A-Za-z0-9_])",
                "<USER>",
                sanitized,
                flags=re.IGNORECASE,
            )
    except Exception:
        pass

    if len(sanitized) > _MAX_LOG_TEXT_LEN:
        sanitized = sanitized[: _MAX_LOG_TEXT_LEN - 3] + "..."
    return sanitized
