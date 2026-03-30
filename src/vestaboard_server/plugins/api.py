from __future__ import annotations

from typing import Any, Callable, TypeVar, cast

from vestaboard_server.registry import OutputFormat, PluginSpec, register_plugin

F = TypeVar("F", bound=Callable[..., Any])


def plugin(
    plugin_id: str,
    *,
    description: str = "",
    output_format: OutputFormat = OutputFormat.FULL_BOARD,
) -> Callable[[F], F]:
    """Register a display plugin. The callable must return a value compatible with ``output_format``.

    For :py:class:`OutputFormat.FULL_BOARD`, return a ``vesta.chars.Rows`` grid (6×22 character codes).
    """

    def decorator(fn: F) -> F:
        register_plugin(
            PluginSpec(
                plugin_id=plugin_id,
                description=description,
                output_format=output_format,
                callable=fn,
            )
        )
        return cast(F, fn)

    return decorator
