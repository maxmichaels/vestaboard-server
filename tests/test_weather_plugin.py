from __future__ import annotations

import importlib

import pytest
from vesta import Color

from vestaboard_server.context import PluginContext
from vestaboard_server.runner import render_display
from vestaboard_server.config import DisplayConfig


def _import_weather() -> None:
    importlib.import_module("vestaboard_server.plugins.weather")


def test_weather_display_builds_board(monkeypatch: pytest.MonkeyPatch) -> None:
    _import_weather()

    calls: list[str] = []

    def fake_get(url: str) -> object:
        calls.append(url)
        if "geocoding-api.open-meteo.com" in url:
            return {
                "results": [
                    {
                        "name": "Test City",
                        "admin1": "New Jersey",
                        "country_code": "US",
                        "latitude": 1.0,
                        "longitude": 2.0,
                        "postcodes": ["00000"],
                    }
                ]
            }
        if "api.open-meteo.com" in url:
            assert "forecast_days=5" in url
            return {
                "current": {"temperature_2m": 65.0, "precipitation_probability": 10.0},
                "daily": {
                    "time": [
                        "2026-03-30",
                        "2026-03-31",
                        "2026-04-01",
                        "2026-04-02",
                        "2026-04-03",
                    ],
                    "temperature_2m_max": [80.0, 78.0, 72.0, 70.0, 68.0],
                    "precipitation_probability_max": [5.0, 10.0, 20.0, 0.0, 15.0],
                },
            }
        raise AssertionError(f"unexpected url: {url}")

    log = __import__("logging").getLogger("test")
    ctx = PluginContext(log=log, http_get_json=fake_get)

    display = DisplayConfig(
        plugin_id="weather",
        duration_seconds=1,
        refresh_interval_seconds=1,
        args={"zip_code": "00000", "country_code": "US", "temperature_unit": "fahrenheit"},
    )

    rows = render_display(ctx, display)
    assert len(rows) == 6
    assert len(rows[0]) == 22
    # First forecast row is Monday 2026-03-30 (ORANGE label chip at row start)
    assert rows[1][0] == int(Color.ORANGE)
    assert any("geocoding-api.open-meteo.com" in c for c in calls)
    assert any("api.open-meteo.com" in c for c in calls)
