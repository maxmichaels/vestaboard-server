from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Awaitable, Callable

from vesta import LocalClient
from vesta.chars import Rows, validate_rows

from vestaboard_server.config import AppConfig, DisplayConfig
from vestaboard_server.context import PluginContext
from vestaboard_server.registry import OutputFormat, get_plugin


@dataclass(frozen=True)
class _ScheduleEvent:
    when: datetime
    display_index: int
    time_index: int
    display: DisplayConfig


def render_display(ctx: PluginContext, display: DisplayConfig) -> Rows:
    spec = get_plugin(display.plugin_id)
    if spec.output_format is not OutputFormat.FULL_BOARD:
        raise NotImplementedError(f"Unsupported output format: {spec.output_format!r}")

    rows = spec.callable(ctx, **dict(display.args))
    validate_rows(rows)
    return rows


def _now_or_local(now_fn: Callable[[], datetime] | None) -> datetime:
    now = datetime.now().astimezone() if now_fn is None else now_fn()
    return now if now.tzinfo is not None else now.astimezone()


def _event_schedule(cfg: AppConfig, now: datetime) -> list[_ScheduleEvent]:
    tz = now.tzinfo
    if tz is None:
        raise ValueError("schedule lookup requires an aware datetime")

    events: list[_ScheduleEvent] = []
    for day_offset in (-1, 0, 1):
        day = now.date() + timedelta(days=day_offset)
        for display_index, display in enumerate(cfg.displays):
            if not display.run_at:
                continue
            for time_index, run_at in enumerate(display.run_at):
                events.append(
                    _ScheduleEvent(
                        when=datetime.combine(day, run_at, tzinfo=tz),
                        display_index=display_index,
                        time_index=time_index,
                        display=display,
                    )
                )
    return events


def _current_event(cfg: AppConfig, now: datetime) -> _ScheduleEvent:
    events = [event for event in _event_schedule(cfg, now) if event.when <= now]
    if not events:
        raise ValueError("no scheduled plugin run times configured")
    return max(events, key=lambda e: (e.when, e.display_index, e.time_index))


def _next_event(cfg: AppConfig, now: datetime) -> _ScheduleEvent | None:
    future = [event for event in _event_schedule(cfg, now) if event.when > now]
    if not future:
        return None
    return min(future, key=lambda e: (e.when, e.display_index, e.time_index))


async def _run_time_schedule(
    *,
    cfg: AppConfig,
    ctx: PluginContext,
    write_board: Callable[[Rows], None],
    sleep_fn: Callable[[float], Awaitable[None]],
    now_fn: Callable[[], datetime] | None,
) -> None:
    while True:
        now = _now_or_local(now_fn)
        event = _current_event(cfg, now)
        next_event = _next_event(cfg, now)
        log = ctx.log
        log.info("Showing %s until next scheduled plugin", event.display.plugin_id)

        while True:
            try:
                rows = render_display(ctx, event.display)
                write_board(rows)
            except Exception:
                log.exception("plugin %s failed", event.display.plugin_id)

            now = _now_or_local(now_fn)
            if next_event is None:
                wait = event.display.refresh_interval_seconds
            else:
                remaining = (next_event.when - now).total_seconds()
                if remaining <= 0:
                    break
                wait = min(event.display.refresh_interval_seconds, remaining)
            await sleep_fn(wait)


async def _run_duration_schedule(
    *,
    cfg: AppConfig,
    ctx: PluginContext,
    write_board: Callable[[Rows], None],
    sleep_fn: Callable[[float], Awaitable[None]],
    monotonic_fn: Callable[[], float],
) -> None:
    log = ctx.log
    displays = cfg.displays
    if not displays:
        raise ValueError("no displays configured")

    while True:
        for display in displays:
            if display.duration_seconds is None:
                raise ValueError("legacy duration mode requires duration_seconds on every display")
            log.info("Showing %s for %.0fs", display.plugin_id, display.duration_seconds)
            deadline = monotonic_fn() + display.duration_seconds

            while monotonic_fn() < deadline:
                try:
                    rows = render_display(ctx, display)
                    write_board(rows)
                except Exception:
                    log.exception("plugin %s failed", display.plugin_id)

                remaining = deadline - monotonic_fn()
                if remaining <= 0:
                    break
                wait = min(display.refresh_interval_seconds, remaining)
                await sleep_fn(wait)


async def run_forever(
    *,
    cfg: AppConfig,
    ctx: PluginContext,
    write_board: Callable[[Rows], None],
    sleep_fn: Callable[[float], Awaitable[None]] | None = None,
    monotonic_fn: Callable[[], float] | None = None,
    now_fn: Callable[[], datetime] | None = None,
) -> None:
    """Run configured plugin schedules and keep refreshing the active plugin."""

    _sleep = asyncio.sleep if sleep_fn is None else sleep_fn
    _mono = time.monotonic if monotonic_fn is None else monotonic_fn
    if any(display.run_at for display in cfg.displays):
        if not all(display.run_at for display in cfg.displays):
            raise ValueError("config: schedule.displays must not mix run_at and duration_seconds entries")
        await _run_time_schedule(cfg=cfg, ctx=ctx, write_board=write_board, sleep_fn=_sleep, now_fn=now_fn)
        return

    await _run_duration_schedule(cfg=cfg, ctx=ctx, write_board=write_board, sleep_fn=_sleep, monotonic_fn=_mono)


def make_board_writer(client: LocalClient, log: logging.Logger) -> Callable[[Rows], None]:
    def _write(rows: Rows) -> None:
        ok = client.write_message(rows)
        if not ok:
            log.warning("Vestaboard write_message returned False")

    return _write


def run_blocking(cfg: AppConfig, ctx: PluginContext, client: LocalClient) -> None:
    writer = make_board_writer(client, ctx.log)
    asyncio.run(run_forever(cfg=cfg, ctx=ctx, write_board=writer))
