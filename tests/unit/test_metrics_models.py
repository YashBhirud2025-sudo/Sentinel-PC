"""Unit tests for normalized metric models and centralized unit conversions."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from sentinel_pc.models.metrics import (
    BYTES_PER_GIB,
    BYTES_PER_KIB,
    BYTES_PER_MIB,
    MetricSample,
    MetricStatus,
    bytes_to_gib,
    bytes_to_kib,
    bytes_to_mib,
    format_bytes,
    format_percent,
    format_rate_bytes_per_sec,
    format_sample,
)


def test_metric_sample_forbids_fabricated_values() -> None:
    now = datetime.now(UTC)
    with pytest.raises(ValueError):
        MetricSample(
            metric_id="cpu.utilization_total",
            value=0.0,
            unit="%",
            timestamp_utc=now,
            source="test",
            status=MetricStatus.UNAVAILABLE,
        )
    with pytest.raises(ValueError):
        MetricSample(
            metric_id="cpu.utilization_total",
            value=None,
            unit="%",
            timestamp_utc=now,
            source="test",
            status=MetricStatus.VALID,
        )
    with pytest.raises(ValueError):
        MetricSample.unavailable(
            metric_id="cpu.utilization_total",
            unit="%",
            timestamp_utc=now,
            source="test",
            status=MetricStatus.VALID,
        )


def test_unit_conversions_and_formatting() -> None:
    assert bytes_to_kib(2048) == pytest.approx(2.0)
    assert bytes_to_mib(BYTES_PER_MIB * 5) == pytest.approx(5.0)
    assert bytes_to_gib(BYTES_PER_GIB * 2) == pytest.approx(2.0)

    assert format_bytes(None) == "Unavailable"
    assert format_bytes(512) == "512 B"
    assert format_bytes(2 * BYTES_PER_KIB) == "2.0 KiB"
    assert format_bytes(3 * BYTES_PER_MIB) == "3.0 MiB"
    assert format_bytes(2 * BYTES_PER_GIB) == "2.00 GiB"

    assert format_rate_bytes_per_sec(None) == "Unavailable"
    assert format_rate_bytes_per_sec(-1.0) == "Unavailable"
    assert format_rate_bytes_per_sec(500.0) == "500 B/s"
    assert format_rate_bytes_per_sec(2048.0) == "2.0 KiB/s"
    assert format_rate_bytes_per_sec(2 * BYTES_PER_MIB) == "2.00 MiB/s"

    assert format_percent(None) == "Unavailable"
    assert format_percent(37.45, decimals=1) == "37.5%"


def test_format_sample_respects_status() -> None:
    now = datetime.now(UTC)
    valid = MetricSample.valid("cpu.utilization_total", 19.2, "%", now, "psutil")
    denied = MetricSample.unavailable(
        "disk.volume.used_percent", "%", now, "psutil", status=MetricStatus.PERMISSION_DENIED
    )
    unavail = MetricSample.unavailable("network.io.upload_bytes_per_sec", "B/s", now, "psutil")

    assert format_sample(valid) == "19.2%"
    assert format_sample(denied) == "Permission denied"
    assert format_sample(unavail) == "Unavailable"
