"""Local, size-limited, redacted logging setup for Sentinel PC."""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

from sentinel_pc.security.redaction import redact_text

LOG_MAX_BYTES = 1_048_576  # 1 MiB per file
LOG_BACKUP_COUNT = 3
LOGGER_NAME = "sentinel_pc"


def get_app_data_dir() -> Path:
    """Return the user-scoped local application data directory."""
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        return Path(local_app_data) / "SentinelPC"
    if os.name == "nt":
        return Path.home() / "AppData" / "Local" / "SentinelPC"
    return Path.home() / ".local" / "share" / "SentinelPC"


class RedactingFormatter(logging.Formatter):
    """Formatter that scrubs usernames, home paths, and secret-like tokens."""

    def format(self, record: logging.LogRecord) -> str:
        formatted = super().format(record)
        return "\n".join(redact_text(line) for line in formatted.splitlines())


def configure_logging(
    log_dir: Path | None = None,
    level: int = logging.INFO,
) -> logging.Logger:
    """Configure the rotating file logger for Sentinel PC."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False

    # Close and clear existing handlers so re-configuration in tests is clean.
    for existing in list(logger.handlers):
        logger.removeHandler(existing)
        existing.close()

    target_dir = log_dir if log_dir is not None else get_app_data_dir() / "logs"
    formatter = RedactingFormatter(
        fmt="%(asctime)sZ | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        log_file = target_dir / "sentinel_pc.log"
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        # Never fail startup if the local log directory cannot be created.
        logger.addHandler(logging.NullHandler())

    return logger
