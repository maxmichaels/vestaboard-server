from __future__ import annotations

import asyncio
import logging
import time
from typing import Awaitable, Callable

from vesta import LocalClient
from vesta.chars import Rows, validate_rows

from vestaboard_server.config import AppConfig, DisplayConfig
from vestaboard_server.context import PluginContext
from vestaboard_server.registry import OutputFormat, get_plugin


def render_display(ctx: PluginContext, display: DisplayConfig) -> Rows:
    spec = get_plugin(display.plugin_id)
    if spec.output_format is not OutputFormat.FULL_BOARD:
        raise NotImplementedError(f"Unsupported output format: {spec.output_format!r}")

    rows = spec.callable(ctx, **dict(display.args))
    validate_rows(rows)
    return rows


async def run_forever(
    *,
    cfg: AppConfig,
    ctx: PluginContext,
    write_board: Callable[[Rows], None],
    sleep_fn: Callable[[float], Awaitable[None]] | None = None,
    monotonic_fn: Callable[[], float] | None = None,
) -> None:
    """Rotate configured displays, refreshing each on ``refresh_interval_seconds``."""

    _sleep = asyncio.sleep if sleep_fn is None else sleep_fn
    _mono = time.monotonic if monotonic_fn is None else monotonic_fn

    log = ctx.log
    displays = cfg.displays
    if not displays:
        raise ValueError("no displays configured")

    while True:
        for display in displays:
            log.info("Showing %s for %.0fs", display.plugin_id, display.duration_seconds)
            deadline = _mono() + display.duration_seconds

            while _mono() < deadline:
                try:
                    rows = render_display(ctx, display)
                    write_board(rows)
                except Exception:
                    log.exception("plugin %s failed", display.plugin_id)

                remaining = deadline - _mono()
                if remaining <= 0:
                    break
                wait = min(display.refresh_interval_seconds, remaining)
                await _sleep(wait)


def make_board_writer(client: LocalClient, log: logging.Logger) -> Callable[[Rows], None]:
    def _write(rows: Rows) -> None:
        ok = client.write_message(rows)
        if not ok:
            log.warning("Vestaboard write_message returned False")

    return _write


def run_blocking(cfg: AppConfig, ctx: PluginContext, client: LocalClient) -> None:
    writer = make_board_writer(client, ctx.log)
    asyncio.run(run_forever(cfg=cfg, ctx=ctx, write_board=writer))
