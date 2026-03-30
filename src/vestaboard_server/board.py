from __future__ import annotations

from typing import Sequence

from vesta import Color, encode, encode_row
from vesta.chars import COLS, ROWS, Row, Rows


def blank_board(*, fill: int = Color.BLANK) -> Rows:
    return [[fill] * COLS for _ in range(ROWS)]


def blit_rows(dst: Rows, src: Rows, dst_row: int = 0) -> None:
    for i, row in enumerate(src):
        r = dst_row + i
        if 0 <= r < ROWS:
            dst[r] = list(row)


def set_row(dst: Rows, row_index: int, row: Row) -> None:
    if not (0 <= row_index < ROWS):
        raise ValueError("row_index out of range")
    if len(row) != COLS:
        raise ValueError("row must have COLS entries")
    dst[row_index] = list(row)


def paint_patch(
    dst: Rows,
    *,
    top: int,
    left: int,
    pattern: Sequence[Sequence[int]],
    transparent: int | None = None,
) -> None:
    """Paint a small color-block sprite onto the board."""
    for y, line in enumerate(pattern):
        r = top + y
        if not (0 <= r < ROWS):
            continue
        for x, code in enumerate(line):
            c = left + x
            if not (0 <= c < COLS):
                continue
            if transparent is not None and int(code) == transparent:
                continue
            dst[r][c] = int(code)


def labeled_line(label_color: int, label: str, text: str, *, align: str = "left") -> Row:
    inner = f"{{{int(label_color)}}} {label} {text}"
    return encode_row(inner, align=align, fill=Color.BLANK)


def labeled_line_truncated(
    label_color: int,
    label: str,
    text: str,
    *,
    align: str = "left",
    max_encoded: int = COLS,
) -> Row:
    """Like :func:`labeled_line`, but shorten ``text`` so encoding uses at most ``max_encoded`` codes."""
    prefix = f"{{{int(label_color)}}} {label} "
    t = text
    while t and len(encode(prefix + t)) > max_encoded:
        t = t[:-1]
    return labeled_line(label_color, label, t, align=align)


def weather_sun_sprite() -> list[list[int]]:
    """Simple sun motif using color chips (fits in an 8×5 patch)."""
    B = Color.BLANK
    Y = int(Color.YELLOW)
    O = int(Color.ORANGE)
    return [
        [B, B, B, Y, Y, B, B, B],
        [B, Y, B, Y, Y, B, Y, B],
        [B, B, Y, O, O, Y, B, B],
        [B, Y, B, Y, Y, B, Y, B],
        [B, B, B, Y, Y, B, B, B],
    ]


def weather_rain_sprite() -> list[list[int]]:
    """Small rain streaks for wet days."""
    B = Color.BLANK
    V = int(Color.VIOLET)
    B_ = int(Color.BLUE)
    return [
        [B, V, B, V, B, V, B, V],
        [B, B_, B, B_, B, B_, B, B_],
        [B, B_, B, B_, B, B_, B, B_],
        [B, B_, B, B_, B, B_, B, B_],
        [B, B_, B, B_, B, B_, B, B_],
    ]


