from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict

from vesta.chars import Rows


class OutputFormat(str, Enum):
    """How the server interprets a plugin's return value."""

    FULL_BOARD = "full_board"


@dataclass(frozen=True)
class PluginSpec:
    plugin_id: str
    description: str
    output_format: OutputFormat
    callable: Callable[..., Any]


_REGISTRY: Dict[str, PluginSpec] = {}


def register_plugin(spec: PluginSpec) -> None:
    if spec.plugin_id in _REGISTRY:
        raise ValueError(f"duplicate plugin_id registered: {spec.plugin_id!r}")
    _REGISTRY[spec.plugin_id] = spec


def get_plugin(plugin_id: str) -> PluginSpec:
    try:
        return _REGISTRY[plugin_id]
    except KeyError as e:
        raise KeyError(f"unknown plugin_id: {plugin_id!r}") from e


def clear_registry() -> None:
    """Test hook: reset registered plugins."""
    _REGISTRY.clear()


def all_plugin_ids() -> tuple[str, ...]:
    return tuple(sorted(_REGISTRY))
