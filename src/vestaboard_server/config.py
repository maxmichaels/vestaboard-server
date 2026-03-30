from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import yaml

_ENV_PATTERN = re.compile(r"\$\{([^}:]+)(?::-([^}]*))?\}")


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):

        def repl(m: re.Match[str]) -> str:
            name, default = m.group(1), m.group(2)
            if name in os.environ:
                return os.environ[name]
            if default is not None:
                return default
            return ""

        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    return value


@dataclass(frozen=True)
class VestaboardConfig:
    base_url: str
    local_api_key: str


@dataclass(frozen=True)
class DisplayConfig:
    plugin_id: str
    duration_seconds: float
    refresh_interval_seconds: float
    args: Mapping[str, Any]


@dataclass(frozen=True)
class AppConfig:
    vestaboard: VestaboardConfig
    plugin_modules: tuple[str, ...]
    displays: tuple[DisplayConfig, ...]


def _require_str(d: Mapping[str, Any], key: str) -> str:
    v = d.get(key)
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"config: {key!r} must be a non-empty string")
    return v


def _require_positive_number(d: Mapping[str, Any], key: str) -> float:
    v = d.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"config: {key!r} must be a number")
    x = float(v)
    if x <= 0:
        raise ValueError(f"config: {key!r} must be > 0")
    return x


def load_config(path: str | os.PathLike[str]) -> AppConfig:
    p = Path(path)
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("config root must be a mapping")

    data = _expand_env(raw)

    vb = data.get("vestaboard")
    if not isinstance(vb, dict):
        raise ValueError("config: missing vestaboard section")

    base_url = _require_str(vb, "base_url")

    key_env = vb.get("local_api_key_env")
    key_inline = vb.get("local_api_key")
    if isinstance(key_env, str) and key_env.strip():
        api_key = os.environ.get(key_env.strip(), "")
    elif isinstance(key_inline, str) and key_inline.strip():
        api_key = key_inline.strip()
    else:
        raise ValueError(
            "config: set vestaboard.local_api_key_env (recommended) or vestaboard.local_api_key"
        )
    if not api_key:
        env_name = key_env.strip() if isinstance(key_env, str) and key_env.strip() else None
        hint = (
            "check vestaboard.local_api_key in YAML or set the env var inside the container."
        )
        if env_name:
            hint = (
                f"os.environ[{env_name!r}] is unset or empty where the app runs. "
                "For Docker Compose, add that variable to a project `.env` file next to "
                "`docker-compose.yml` (Compose loads it automatically) or export it in the "
                "same shell before `docker compose up`. "
                "Verify with: `docker compose run --rm --no-deps vestaboard-server env | grep VESTA`"
            )
        raise ValueError(f"config: Vestaboard Local API key is empty — {hint}")

    mods = data.get("plugin_modules")
    if not isinstance(mods, list) or not all(isinstance(x, str) for x in mods):
        raise ValueError("config: plugin_modules must be a list of import paths (strings)")
    plugin_modules = tuple(str(x) for x in mods)

    sched = data.get("schedule")
    if not isinstance(sched, dict):
        raise ValueError("config: missing schedule section")
    displays_raw = sched.get("displays")
    if not isinstance(displays_raw, list) or not displays_raw:
        raise ValueError("config: schedule.displays must be a non-empty list")

    displays: list[DisplayConfig] = []
    for i, item in enumerate(displays_raw):
        if not isinstance(item, dict):
            raise ValueError(f"config: schedule.displays[{i}] must be a mapping")
        pid = _require_str(item, "plugin_id")
        duration = _require_positive_number(item, "duration_seconds")
        refresh = _require_positive_number(item, "refresh_interval_seconds")
        args = item.get("args") or {}
        if not isinstance(args, dict):
            raise ValueError(f"config: schedule.displays[{i}].args must be a mapping")
        displays.append(
            DisplayConfig(
                plugin_id=pid,
                duration_seconds=duration,
                refresh_interval_seconds=refresh,
                args=args,
            )
        )

    return AppConfig(
        vestaboard=VestaboardConfig(base_url=base_url, local_api_key=api_key),
        plugin_modules=plugin_modules,
        displays=tuple(displays),
    )


def import_plugin_modules(module_paths: Sequence[str]) -> None:
    for mod in module_paths:
        __import__(mod, level=0)
