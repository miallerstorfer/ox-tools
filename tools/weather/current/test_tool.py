"""Tests for weather_current tool."""

import pytest

from server.executor import ToolExecutor
from server.permissions import PermissionManager
from server.registry import ToolRegistry
from server.schemas import ExecRequest


def _setup():
    registry = ToolRegistry()
    registry.scan()
    perms = PermissionManager()
    perms.load()
    return ToolExecutor(registry, perms)


@pytest.mark.network
def test_weather_current_fields():
    """Output contains all expected fields."""
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_current",
        arguments={},
        agent="reader",
    ))
    assert result.success, f"Error: {result.error}"
    expected_fields = [
        "temperature_c", "apparent_temperature_c", "humidity_percent",
        "precipitation_mm", "wind_speed_kmh", "wind_direction_deg",
        "weather_description", "timestamp",
    ]
    for field in expected_fields:
        assert field in result.result, f"Field '{field}' missing"


@pytest.mark.network
def test_weather_current_plausibility():
    """Values are in plausible ranges."""
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_current",
        arguments={},
        agent="reader",
    ))
    assert result.success
    r = result.result
    assert -40 <= r["temperature_c"] <= 50
    assert 0 <= r["humidity_percent"] <= 100
    assert r["wind_speed_kmh"] >= 0


@pytest.mark.network
def test_weather_current_custom_location():
    """Works with custom coordinates."""
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_current",
        arguments={"latitude": 51.51, "longitude": -0.13, "timezone": "Europe/London"},
        agent="reader",
    ))
    assert result.success
    assert result.result["latitude"] == 51.51
