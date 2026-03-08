"""Tests for weather_forecast tool."""

from datetime import datetime, timedelta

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
def test_forecast_default_3_days():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_forecast",
        arguments={},
        agent="reader",
    ))
    assert result.success, f"Error: {result.error}"
    assert len(result.result["forecast"]) == 3


@pytest.mark.network
def test_forecast_1_day():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_forecast",
        arguments={"days": 1},
        agent="reader",
    ))
    assert result.success
    assert len(result.result["forecast"]) == 1


@pytest.mark.network
def test_forecast_plausibility():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_forecast",
        arguments={},
        agent="reader",
    ))
    assert result.success
    for day in result.result["forecast"]:
        assert -40 <= day["temperature_min_c"] <= 50
        assert -40 <= day["temperature_max_c"] <= 50
        assert day["temperature_min_c"] <= day["temperature_max_c"]
        assert day["precipitation_sum_mm"] >= 0


@pytest.mark.network
def test_forecast_chronological():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_forecast",
        arguments={},
        agent="reader",
    ))
    assert result.success
    dates = [day["date"] for day in result.result["forecast"]]
    assert dates == sorted(dates)


@pytest.mark.network
def test_forecast_starts_today():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="weather_forecast",
        arguments={},
        agent="reader",
    ))
    assert result.success
    first_date = result.result["forecast"][0]["date"]
    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    assert first_date in (today, tomorrow)
