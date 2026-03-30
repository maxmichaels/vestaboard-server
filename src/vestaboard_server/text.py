from __future__ import annotations

# Mirrors vesta printable set (uppercase letters, digits, limited punctuation).
_ALLOWED = set(
    " ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890!@#$() - +&=;: '\"%,. /? °"
)


def sanitize_vestaboard_text(value: str, *, max_len: int | None = None) -> str:
    cleaned = "".join(ch if ch in _ALLOWED else " " for ch in value.upper())
    cleaned = " ".join(cleaned.split())
    if max_len is not None:
        cleaned = cleaned[:max_len]
    return cleaned
