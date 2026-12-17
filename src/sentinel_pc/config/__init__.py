"""Configuration defaults and settings management."""

from sentinel_pc.config.defaults import (
    DEFAULT_CHART_POINTS,
    DEFAULT_OVERVIEW_INTERVAL_MS,
    DEFAULT_PROCESS_INTERVAL_MS,
    LOW_OVERHEAD_OVERVIEW_INTERVAL_MS,
    LOW_OVERHEAD_PROCESS_INTERVAL_MS,
)
from sentinel_pc.config.settings import (
    AppSettings,
    SettingsLoadResult,
    load_settings,
    save_settings,
)

__all__ = [
    "DEFAULT_CHART_POINTS",
    "DEFAULT_OVERVIEW_INTERVAL_MS",
    "DEFAULT_PROCESS_INTERVAL_MS",
    "LOW_OVERHEAD_OVERVIEW_INTERVAL_MS",
    "LOW_OVERHEAD_PROCESS_INTERVAL_MS",
    "AppSettings",
    "SettingsLoadResult",
    "load_settings",
    "save_settings",
]
