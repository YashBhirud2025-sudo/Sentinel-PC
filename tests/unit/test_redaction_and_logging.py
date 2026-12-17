"""Unit tests for log/path redaction and rotating file logging."""

from __future__ import annotations

import logging
from pathlib import Path

from sentinel_pc.logging_setup import LOGGER_NAME, configure_logging
from sentinel_pc.security.redaction import redact_text


def test_redact_text_scrubs_user_paths_and_tokens() -> None:
    raw = r"Error opening C:\Users\AliceSmith\secret.txt --token=supersecret123 Bearer abcdef.123"
    cleaned = redact_text(raw)
    assert "AliceSmith" not in cleaned
    assert "supersecret123" not in cleaned
    assert "abcdef.123" not in cleaned
    assert "<USER>" in cleaned
    assert "<REDACTED>" in cleaned


def test_redact_text_strips_newlines_and_caps_length() -> None:
    raw = "Line1\nLine2\r\n" + ("x" * 500)
    cleaned = redact_text(raw)
    assert "\n" not in cleaned
    assert "\r" not in cleaned
    assert len(cleaned) <= 300
    assert cleaned.endswith("...")


def test_configure_logging_writes_redacted_file(tmp_path: Path) -> None:
    logger = configure_logging(log_dir=tmp_path, level=logging.INFO)
    logger.info(r"Reading C:\Users\BobExample\notes.txt with --password=mysecret")

    for handler in logger.handlers:
        handler.flush()
        handler.close()
    logger.handlers.clear()

    log_file = tmp_path / "sentinel_pc.log"
    assert log_file.exists()
    content = log_file.read_text(encoding="utf-8")
    assert "BobExample" not in content
    assert "mysecret" not in content
    assert LOGGER_NAME in content
