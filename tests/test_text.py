from __future__ import annotations

from vestaboard_server.text import sanitize_vestaboard_text


def test_sanitize_strips_unsupported_chars() -> None:
    assert sanitize_vestaboard_text("café SF") == "CAF SF"


def test_sanitize_truncates() -> None:
    assert len(sanitize_vestaboard_text("ABCDEFGHIJKLMNOPQRSTUVWXYZ", max_len=5)) == 5
