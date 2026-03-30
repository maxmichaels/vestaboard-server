from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlencode


@dataclass
class PluginContext:
    """Runtime context passed to every plugin invocation."""

    log: logging.Logger
    http_get_json: Callable[[str], Any]


def default_http_get_json(url: str, *, timeout_s: float = 15.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "vestaboard-server/0.1"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def make_context(log: logging.Logger) -> PluginContext:
    return PluginContext(log=log, http_get_json=default_http_get_json)
