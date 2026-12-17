"""Local JSON settings loader and writer with safe validation."""

from __future__ import annotations

import contextlib
import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sentinel_pc.config.defaults import (
    DEFAULT_CHART_POINTS,
    DEFAULT_OVERVIEW_INTERVAL_MS,
    DEFAULT_PROCESS_INTERVAL_MS,
    DEFAULT_WINDOW_HEIGHT,
    DEFAULT_WINDOW_WIDTH,
    MAX_CHART_POINTS,
    MAX_OVERVIEW_INTERVAL_MS,
    MAX_PROCESS_INTERVAL_MS,
    MAX_WINDOW_HEIGHT,
    MAX_WINDOW_WIDTH,
    MIN_CHART_POINTS,
    MIN_OVERVIEW_INTERVAL_MS,
    MIN_PROCESS_INTERVAL_MS,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
)
from sentinel_pc.logging_setup import LOGGER_NAME, get_app_data_dir

_logger = logging.getLogger(f"{LOGGER_NAME}.config")


def default_settings_path() -> Path:
    """Return the default settings.json location in user AppData."""
    return get_app_data_dir() / "settings.json"


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> tuple[int, bool]:
    if isinstance(value, bool) or not isinstance(value, int):
        return default, False
    clamped = max(minimum, min(maximum, value))
    return clamped, clamped == value


def _parse_bool(value: Any, default: bool) -> tuple[bool, bool]:
    if isinstance(value, bool):
        return value, True
    return default, False


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Validated local settings for Sentinel PC."""

    overview_interval_ms: int = DEFAULT_OVERVIEW_INTERVAL_MS
    process_interval_ms: int = DEFAULT_PROCESS_INTERVAL_MS
    chart_history_points: int = DEFAULT_CHART_POINTS
    low_overhead_mode: bool = False
    show_idle_process: bool = False
    window_width: int = DEFAULT_WINDOW_WIDTH
    window_height: int = DEFAULT_WINDOW_HEIGHT


@dataclass(frozen=True, slots=True)
class SettingsLoadResult:
    """Result of loading settings, carrying any non-fatal recovery warning."""

    settings: AppSettings
    warning: str | None = None


def load_settings(path: Path | None = None) -> SettingsLoadResult:
    """Load settings from JSON, recovering cleanly to defaults on error."""
    target = path if path is not None else default_settings_path()
    if not target.exists():
        return SettingsLoadResult(settings=AppSettings())

    try:
        raw_text = target.read_text(encoding="utf-8")
        payload = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        _logger.warning(
            "Failed to parse settings file (%s); falling back to defaults.", type(exc).__name__
        )
        return SettingsLoadResult(
            settings=AppSettings(),
            warning="Saved settings were unreadable or corrupted and have been reset to defaults.",
        )

    if not isinstance(payload, dict):
        _logger.warning("Settings root must be a JSON object; falling back to defaults.")
        return SettingsLoadResult(
            settings=AppSettings(),
            warning="Saved settings had an invalid structure and were reset to defaults.",
        )

    invalid_fields: list[str] = []

    def get_int(key: str, default: int, lo: int, hi: int) -> int:
        if key not in payload:
            return default
        val, ok = _clamp_int(payload[key], default, lo, hi)
        if not ok:
            invalid_fields.append(key)
        return val

    def get_bool(key: str, default: bool) -> bool:
        if key not in payload:
            return default
        val, ok = _parse_bool(payload[key], default)
        if not ok:
            invalid_fields.append(key)
        return val

    settings = AppSettings(
        overview_interval_ms=get_int(
            "overview_interval_ms",
            DEFAULT_OVERVIEW_INTERVAL_MS,
            MIN_OVERVIEW_INTERVAL_MS,
            MAX_OVERVIEW_INTERVAL_MS,
        ),
        process_interval_ms=get_int(
            "process_interval_ms",
            DEFAULT_PROCESS_INTERVAL_MS,
            MIN_PROCESS_INTERVAL_MS,
            MAX_PROCESS_INTERVAL_MS,
        ),
        chart_history_points=get_int(
            "chart_history_points",
            DEFAULT_CHART_POINTS,
            MIN_CHART_POINTS,
            MAX_CHART_POINTS,
        ),
        low_overhead_mode=get_bool("low_overhead_mode", False),
        show_idle_process=get_bool("show_idle_process", False),
        window_width=get_int(
            "window_width",
            DEFAULT_WINDOW_WIDTH,
            MIN_WINDOW_WIDTH,
            MAX_WINDOW_WIDTH,
        ),
        window_height=get_int(
            "window_height",
            DEFAULT_WINDOW_HEIGHT,
            MIN_WINDOW_HEIGHT,
            MAX_WINDOW_HEIGHT,
        ),
    )

    warning: str | None = None
    if invalid_fields:
        warning = (
            "Some saved settings were out of range or invalid "
            f"({', '.join(invalid_fields)}) and were safely adjusted."
        )
        _logger.warning("Adjusted invalid settings fields: %s", ", ".join(invalid_fields))

    return SettingsLoadResult(settings=settings, warning=warning)


def save_settings(settings: AppSettings, path: Path | None = None) -> bool:
    """Persist validated settings atomically to local JSON."""
    target = path if path is not None else default_settings_path()
    tmp_path = target.with_suffix(".json.tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(asdict(settings), indent=2, sort_keys=True) + "\n"
        tmp_path.write_text(serialized, encoding="utf-8")
        os.replace(tmp_path, target)
        return True
    except OSError as exc:
        _logger.warning("Unable to save settings (%s).", type(exc).__name__)
        if tmp_path.exists():
            with contextlib.suppress(OSError):
                tmp_path.unlink()
        return False
