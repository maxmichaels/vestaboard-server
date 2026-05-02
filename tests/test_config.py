from __future__ import annotations

from pathlib import Path
from datetime import time

import pytest

from vestaboard_server.config import load_config


def test_load_config_minimal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("K", "secret-key")
    p = tmp_path / "c.yaml"
    p.write_text(
        """
vestaboard:
  base_url: "http://example.invalid:7000"
  local_api_key_env: K

plugin_modules:
  - vestaboard_server.plugins.weather

schedule:
  displays:
    - plugin_id: weather
      run_at:
        - "08:00"
        - "12:30"
      refresh_interval_seconds: 5
      args:
        zip_code: "94107"
""",
        encoding="utf-8",
    )

    cfg = load_config(p)
    assert cfg.vestaboard.base_url == "http://example.invalid:7000"
    assert cfg.vestaboard.local_api_key == "secret-key"
    assert cfg.plugin_modules == ("vestaboard_server.plugins.weather",)
    assert len(cfg.displays) == 1
    d0 = cfg.displays[0]
    assert d0.plugin_id == "weather"
    assert d0.run_at == (time(8, 0), time(12, 30))
    assert d0.refresh_interval_seconds == 5
    assert d0.args["zip_code"] == "94107"


def test_env_substitution_inline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VB_KEY", "abc")
    p = tmp_path / "c.yaml"
    p.write_text(
        """
vestaboard:
  base_url: "http://x"
  local_api_key: "${VB_KEY}"

plugin_modules: []

schedule:
  displays:
    - plugin_id: weather
      run_at: "08:00"
      refresh_interval_seconds: 1
      args: {}
""",
        encoding="utf-8",
    )
    cfg = load_config(p)
    assert cfg.vestaboard.local_api_key == "abc"
