from __future__ import annotations

import asyncio
import importlib
from typing import Any

import pytest

from vestaboard_server.config import AppConfig, DisplayConfig, VestaboardConfig
from vestaboard_server.context import PluginContext
from vestaboard_server.runner import run_forever
from vesta.chars import COLS, ROWS


def _import_weather() -> None:
    importlib.import_module("vestaboard_server.plugins.weather")


def test_run_forever_rotates_and_writes() -> None:
    _import_weather()

    writes: list[int] = []

    def write_board(_rows: object) -> None:
        writes.append(1)

    cfg = AppConfig(
        vestaboard=VestaboardConfig(base_url="http://x", local_api_key="k"),
        plugin_modules=(),
        displays=(
            DisplayConfig(
                plugin_id="weather",
                duration_seconds=0.05,
                refresh_interval_seconds=0.02,
                args={"zip_code": "00000", "country_code": "US"},
            ),
            DisplayConfig(
                plugin_id="weather",
                duration_seconds=0.05,
                refresh_interval_seconds=0.02,
                args={"zip_code": "00001", "country_code": "US"},
            ),
        ),
    )

    log = __import__("logging").getLogger("test")

    def fake_get(url: str) -> dict[str, Any]:
        if "geocoding-api" in url:
            z = "00000" if "name=00000" in url else "00001"
            return {
                "results": [
                    {
                        "name": "A",
                        "admin1": "California",
                        "country_code": "US",
                        "latitude": 3.0,
                        "longitude": 4.0,
                        "postcodes": [z],
                    }
                ]
            }
        return {
            "current": {"temperature_2m": 1.0, "precipitation_probability": 0.0},
            "daily": {
                "time": [
                    "2026-03-30",
                    "2026-03-31",
                    "2026-04-01",
                    "2026-04-02",
                    "2026-04-03",
                ],
                "temperature_2m_max": [70.0, 71.0, 72.0, 73.0, 74.0],
                "precipitation_probability_max": [0.0, 0.0, 0.0, 0.0, 0.0],
            },
        }

    ctx = PluginContext(log=log, http_get_json=fake_get)

    async def fake_sleep(dt: float) -> None:
        mono["t"] += dt
        await asyncio.sleep(0)

    mono = {"t": 0.0}

    def fake_mono() -> float:
        return mono["t"]

    async def main() -> None:
        task = asyncio.create_task(
            run_forever(
                cfg=cfg,
                ctx=ctx,
                write_board=write_board,
                sleep_fn=fake_sleep,
                monotonic_fn=fake_mono,
            )
        )
        await asyncio.sleep(0)
        assert writes
        await asyncio.sleep(0)
        assert len(writes) >= 2
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(main())


def test_render_requires_full_board_grid() -> None:
    importlib.import_module("vestaboard_server.plugins.weather")

    from vestaboard_server.registry import clear_registry, register_plugin
    from vestaboard_server.registry import OutputFormat, PluginSpec

    clear_registry()

    def bad(_ctx: object, **_: object) -> list[list[int]]:
        return [[0] * COLS]  # wrong row count

    register_plugin(PluginSpec("bad", "", OutputFormat.FULL_BOARD, bad))

    log = __import__("logging").getLogger("test")
    ctx = PluginContext(log=log, http_get_json=lambda _u: {})
    display = DisplayConfig("bad", 1, 1, {})

    from vestaboard_server.runner import render_display

    with pytest.raises(ValueError):
        render_display(ctx, display)
