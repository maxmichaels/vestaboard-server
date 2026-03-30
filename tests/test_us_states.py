from __future__ import annotations

from vestaboard_server.us_states import abbreviate_us_admin1


def test_new_jersey_to_nj() -> None:
    assert abbreviate_us_admin1("New Jersey") == "NJ"


def test_unknown_admin1_unchanged() -> None:
    assert abbreviate_us_admin1("Some Territory") == "Some Territory"
