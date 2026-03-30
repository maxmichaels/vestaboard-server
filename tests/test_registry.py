from __future__ import annotations

import pytest

from vestaboard_server.plugins.api import plugin
from vestaboard_server.registry import OutputFormat, PluginSpec, clear_registry, get_plugin, register_plugin
from vesta.chars import COLS, ROWS, Rows


def test_register_and_lookup() -> None:
    clear_registry()

    @plugin("demo")
    def _demo(**kwargs: object) -> Rows:
        return [[0] * COLS for _ in range(ROWS)]

    spec = get_plugin("demo")
    assert spec.plugin_id == "demo"
    assert spec.output_format is OutputFormat.FULL_BOARD


def test_duplicate_registration_raises() -> None:
    clear_registry()

    def fn(**_: object) -> Rows:
        return [[0] * COLS for _ in range(ROWS)]

    register_plugin(PluginSpec("x", "", OutputFormat.FULL_BOARD, fn))
    with pytest.raises(ValueError):
        register_plugin(PluginSpec("x", "", OutputFormat.FULL_BOARD, fn))
