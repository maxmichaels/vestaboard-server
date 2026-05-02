from __future__ import annotations

import asyncio
import importlib
from datetime import datetime, time, timedelta, timezone

import pytest

from vestaboard_server.config import AppConfig, DisplayConfig, VestaboardConfig
from vestaboard_server.context import PluginContext
from vestaboard_server.registry import OutputFormat, PluginSpec, register_plugin
from vestaboard_server.runner import run_forever
from vesta.chars import COLS, ROWS


def test_run_forever_switches_on_schedule() -> None:
    def _board(fill: int) -> list[list[int]]:
        return [[fill] * COLS for _ in range(ROWS)]

    register_plugin(PluginSpec("alpha", "", OutputFormat.FULL_BOARD, lambda _ctx, **_: _board(1)))
    register_plugin(PluginSpec("beta", "", OutputFormat.FULL_BOARD, lambda _ctx, **_: _board(2)))

    writes: list[int] = []

    def write_board(rows: object) -> None:
        writes.append(rows[0][0])  # type: ignore[index]

    cfg = AppConfig(
        vestaboard=VestaboardConfig(base_url="http://x", local_api_key="k"),
        plugin_modules=(),
        displays=(
            DisplayConfig(
                plugin_id="alpha",
                run_at=(time(10, 0),),
                refresh_interval_seconds=0.5,
                args={},
            ),
            DisplayConfig(
                plugin_id="beta",
                run_at=(time(10, 0, 3),),
                refresh_interval_seconds=0.5,
                args={},
            ),
        ),
    )

    log = __import__("logging").getLogger("test")
    ctx = PluginContext(log=log, http_get_json=lambda _u: {})

    mono = {"t": 0.0}
    start = datetime(2026, 3, 31, 10, 0, 1, tzinfo=timezone.utc)

    async def fake_sleep(dt: float) -> None:
        mono["t"] += dt
        await asyncio.sleep(0)

    def fake_now() -> datetime:
        return start + timedelta(seconds=mono["t"])

    async def main() -> None:
        task = asyncio.create_task(
            run_forever(
                cfg=cfg,
                ctx=ctx,
                write_board=write_board,
                sleep_fn=fake_sleep,
                now_fn=fake_now,
            )
        )
        for _ in range(20):
            if 2 in writes:
                break
            await asyncio.sleep(0)
        assert writes[0] == 1
        assert 2 in writes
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
    display = DisplayConfig("bad", (), 1, {})

    from vestaboard_server.runner import render_display

    with pytest.raises(ValueError):
        render_display(ctx, display)
