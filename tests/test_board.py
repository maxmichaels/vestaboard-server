from __future__ import annotations

from vesta.chars import COLS, ROWS

from vestaboard_server.board import blank_board, labeled_line_truncated, weather_sun_sprite
from vesta import Color
from vesta.chars import COLS


def test_blank_board_shape() -> None:
    rows = blank_board()
    assert len(rows) == ROWS
    assert all(len(r) == COLS for r in rows)


def test_sun_sprite_fits_patch() -> None:
    s = weather_sun_sprite()
    assert len(s) == 5
    assert all(len(r) == 8 for r in s)


def test_labeled_line_truncated_shortens_text() -> None:
    row = labeled_line_truncated(
        int(Color.BLUE),
        "LOC",
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        max_encoded=14,
    )
    assert len(row) == COLS
