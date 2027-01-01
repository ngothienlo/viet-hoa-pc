"""Đo bề rộng chữ và xuống dòng. Đơn vị là điểm ảnh của ô chữ 40×40, theo bảng trong exe (0x50BD60)."""

from __future__ import annotations

import functools
import re
import unicodedata

ADVANCE = dict(
    zip(
        (chr(code) for code in range(32, 127)),
        (
            13, 13, 14, 26, 26, 32, 27, 7, 22, 22, 17, 25, 9, 26, 17, 24, 24, 24, 25, 26, 24, 25, 26, 25, 24, 26,
            10, 10, 25, 26, 25, 22, 35, 28, 24, 24, 24, 24, 24, 24, 24, 12, 25, 24, 24, 29, 25, 24, 24, 28, 25, 25,
            24, 24, 24, 29, 28, 25, 28, 13, 18, 13, 24, 23, 14, 24, 24, 24, 25, 24, 18, 25, 24, 10, 16, 24, 10, 32,
            24, 23, 25, 25, 21, 21, 24, 24, 25, 33, 25, 25, 22, 14, 14, 14, 24,
        ),
    )
)  # fmt: skip
OTHER = 22
OTHER_SPACE = 13
# Dòng thoại tiếng Anh dài nhất là 1132, nhưng 99% dưới 930.
TALK_WIDTH = 950
TALK_LINES = 3
# Cụm không tách ra hai dòng.
GLUED = re.compile(
    r"Ma Vương|Điện hạ|Bệ hạ|Hoàng tử|Ma giới|Bảo giới|Thiên giới|Nhân giới|Trái Đất|Trùm Phụ|Thiên Thần|Hắc ám|Hắc Ám|đại ca"
)


@functools.lru_cache(maxsize=65536)
def width(text: str) -> int:
    total = 0
    for char in text:
        base = {"đ": "d", "Đ": "D"}.get(char, unicodedata.normalize("NFD", char)[0])
        total += ADVANCE.get(base, OTHER) + (3 if char in "ơớờởỡợưứừửữựƠỚỜỞỠỢƯỨỪỬỮỰ" else 0)
    return total


def wrap(text: str, limit: int, max_chars: int = 999) -> list[str]:
    """Chia dòng cho gần bằng nhau, không vượt `limit`. Xuống dòng có sẵn trong câu được giữ."""
    lines: list[str] = []
    for part in text.split("\n"):
        lines += _wrap_part(part, limit, max_chars)
    return lines


def _greedy(words: list[str], limit: int, max_chars: int) -> list[str]:
    lines: list[str] = []
    used = limit + 1
    for word in words:
        size = width(word)
        if lines and used + OTHER_SPACE + size <= limit and len(lines[-1]) + 1 + len(word) <= max_chars:
            lines[-1] += " " + word
            used += OTHER_SPACE + size
        else:
            lines.append(word)
            used = size
    return lines


def _glue(match: re.Match) -> str:
    return match.group().replace(" ", "\xa0")


def _wrap_part(text: str, limit: int, max_chars: int) -> list[str]:
    words = [word.replace("\xa0", " ") for word in GLUED.sub(_glue, text).split(" ")]
    best = _greedy(words, limit, max_chars)
    if len(best) == 1:
        return best
    # Cùng số dòng thì hạ giới hạn để các dòng cân nhau.
    low, high = max(width(word) for word in words), limit
    while low < high:
        middle = (low + high) // 2
        trial = _greedy(words, middle, max_chars)
        if len(trial) <= len(best):
            high = middle
        else:
            low = middle + 1
    return _greedy(words, high, max_chars)
