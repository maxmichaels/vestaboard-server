from __future__ import annotations

import importlib
import sys

import pytest

from vestaboard_server.registry import clear_registry

_WEATHER = "vestaboard_server.plugins.weather"


@pytest.fixture(autouse=True)
def _reset_plugin_registry() -> None:
    clear_registry()
    if _WEATHER in sys.modules:
        importlib.reload(sys.modules[_WEATHER])
    yield
    clear_registry()
