from __future__ import annotations

from vesta.chars import COLS, ROWS

from vestaboard_server.board import blank_board, weather_sun_sprite


def test_blank_board_shape() -> None:
    rows = blank_board()
    assert len(rows) == ROWS
    assert all(len(r) == COLS for r in rows)


def test_sun_sprite_fits_patch() -> None:
    s = weather_sun_sprite()
    assert len(s) == 5
    assert all(len(r) == 8 for r in s)
