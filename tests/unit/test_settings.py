"""Unit tests for configuration validation and corrupt-settings recovery."""

from __future__ import annotations

import json
from pathlib import Path

from sentinel_pc.config.defaults import (
    DEFAULT_CHART_POINTS,
    DEFAULT_OVERVIEW_INTERVAL_MS,
    MAX_CHART_POINTS,
    MIN_OVERVIEW_INTERVAL_MS,
)
from sentinel_pc.config.settings import AppSettings, load_settings, save_settings


def test_missing_settings_returns_defaults_without_warning(tmp_path: Path) -> None:
    result = load_settings(tmp_path / "does_not_exist.json")
    assert result.settings == AppSettings()
    assert result.warning is None


def test_round_trip_save_and_load(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    cfg = AppSettings(
        overview_interval_ms=2000,
        process_interval_ms=5000,
        chart_history_points=180,
        low_overhead_mode=True,
        show_idle_process=True,
        window_width=1400,
        window_height=900,
    )
    assert save_settings(cfg, target) is True
    loaded = load_settings(target)
    assert loaded.warning is None
    assert loaded.settings == cfg


def test_corrupt_json_recovers_to_defaults(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    target.write_text("{not valid json!!", encoding="utf-8")

    result = load_settings(target)
    assert result.settings == AppSettings()
    assert result.warning is not None


def test_non_dict_root_recovers_to_defaults(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    target.write_text("[1, 2, 3]", encoding="utf-8")

    result = load_settings(target)
    assert result.settings == AppSettings()
    assert result.warning is not None


def test_out_of_range_and_bool_int_fields_recover_safely(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    target.write_text(
        json.dumps(
            {
                "overview_interval_ms": 10,
                "process_interval_ms": True,
                "chart_history_points": 99999,
                "low_overhead_mode": "yes",
            }
        ),
        encoding="utf-8",
    )

    result = load_settings(target)
    assert result.settings.overview_interval_ms == MIN_OVERVIEW_INTERVAL_MS
    assert result.settings.process_interval_ms == AppSettings().process_interval_ms
    assert result.settings.chart_history_points == MAX_CHART_POINTS
    assert result.settings.low_overhead_mode is False
    assert result.warning is not None
    assert DEFAULT_OVERVIEW_INTERVAL_MS != MIN_OVERVIEW_INTERVAL_MS
    assert DEFAULT_CHART_POINTS != MAX_CHART_POINTS
