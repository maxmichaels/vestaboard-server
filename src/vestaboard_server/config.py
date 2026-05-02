from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import time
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
    run_at: tuple[time, ...]
    refresh_interval_seconds: float
    args: Mapping[str, Any]
    duration_seconds: float | None = None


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


def _require_time_of_day(value: Any, *, key: str) -> time:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"config: {key!r} must be a non-empty string time like '08:30'")
    try:
        parsed = time.fromisoformat(value.strip())
    except ValueError as e:
        raise ValueError(f"config: {key!r} must be a valid 24h time like '08:30'") from e
    if parsed.tzinfo is not None:
        raise ValueError(f"config: {key!r} must be a local time without timezone info")
    return parsed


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
    uses_run_at: bool | None = None
    for i, item in enumerate(displays_raw):
        if not isinstance(item, dict):
            raise ValueError(f"config: schedule.displays[{i}] must be a mapping")
        pid = _require_str(item, "plugin_id")
        refresh = _require_positive_number(item, "refresh_interval_seconds")
        args = item.get("args") or {}
        if not isinstance(args, dict):
            raise ValueError(f"config: schedule.displays[{i}].args must be a mapping")

        run_at_raw = item.get("run_at")
        duration_raw = item.get("duration_seconds")
        has_run_at = run_at_raw is not None
        has_duration = duration_raw is not None
        if has_run_at and has_duration:
            raise ValueError(
                f"config: schedule.displays[{i}] must use either run_at or duration_seconds, not both"
            )
        if uses_run_at is None:
            uses_run_at = has_run_at
        elif uses_run_at != has_run_at:
            raise ValueError(
                "config: schedule.displays must consistently use run_at for all entries "
                "or duration_seconds for all entries"
            )

        run_at: tuple[time, ...] = ()
        duration: float | None = None
        if has_run_at:
            if isinstance(run_at_raw, str):
                run_at_values = [run_at_raw]
            elif isinstance(run_at_raw, Sequence):
                run_at_values = list(run_at_raw)
            else:
                raise ValueError(f"config: schedule.displays[{i}].run_at must be a string or list of strings")
            if not run_at_values:
                raise ValueError(f"config: schedule.displays[{i}].run_at must not be empty")
            run_at = tuple(
                _require_time_of_day(value, key=f"schedule.displays[{i}].run_at[{j}]")
                for j, value in enumerate(run_at_values)
            )
        elif has_duration:
            duration = _require_positive_number(item, "duration_seconds")
        else:
            raise ValueError(
                f"config: schedule.displays[{i}] must define run_at or duration_seconds"
            )

        displays.append(
            DisplayConfig(
                plugin_id=pid,
                run_at=run_at,
                refresh_interval_seconds=refresh,
                args=args,
                duration_seconds=duration,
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
