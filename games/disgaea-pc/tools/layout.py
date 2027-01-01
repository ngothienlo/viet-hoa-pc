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
# Một dòng trong phần giới thiệu lớp nhân vật.
CLASS_WIDTH = 920
# Cụm không tách ra hai dòng.
GLUED = re.compile(
    r"Ma Vương|Điện hạ|Bệ hạ|Hoàng tử|Ma giới|Bảo giới|Thiên giới|Nhân giới|Trái Đất|Trùm Phụ|Thiên Thần|Hắc ám|Hắc Ám|đại ca|"
    r"[Nn]ghị viện|[Nn]ghị sĩ|[Nn]hân vật|[Vv]ật phẩm|[Vv]ũ khí|[Kk]ẻ địch|[Kk]ỹ năng|[Đđ]ồng minh|[Hh]iệu ứng|[Bb]iểu tượng|"
    r"[Cc]huyển sinh|[Tt]hiên thần|[Áá]c ma|[Tt]ình yêu|[Cc]on người|[Ll]oài người|[Ll]âu đài"
)


@functools.lru_cache(maxsize=65536)
def width(text: str) -> int:
    total = 0
    for char in text:
        base = {"đ": "d", "Đ": "D"}.get(char, unicodedata.normalize("NFD", char)[0])
        total += ADVANCE.get(base, OTHER) + (3 if char in "ơớờởỡợưứừửữựƠỚỜỞỠỢƯỨỪỬỮỰ" else 0)
    return total


def wrap(text: str, limit: int, max_chars: int = 999) -> list[str]:
    """Chia dòng không vượt `limit`. Xuống dòng có sẵn trong câu được giữ."""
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
    count = len(_greedy(words, limit, max_chars))
    if count == 1:
        return [text]
    return _best_breaks(words, count, limit, max_chars)


def _best_breaks(words: list[str], count: int, limit: int, max_chars: int) -> list[str]:
    """Chia đúng `count` dòng. Ưu tiên ngắt sau dấu câu, rồi mới tới các dòng dài gần bằng nhau."""
    sizes = [width(word) for word in words]
    target = (sum(sizes) + OTHER_SPACE * (len(words) - count)) / count
    best: list[dict[int, tuple[float, int]]] = [{0: (0.0, 0)}]
    for _line in range(count):
        reached: dict[int, tuple[float, int]] = {}
        for start, (cost, _from) in best[-1].items():
            used, chars = -OTHER_SPACE, -1
            for end in range(start + 1, len(words) + 1):
                used += OTHER_SPACE + sizes[end - 1]
                chars += 1 + len(words[end - 1])
                if end > start + 1 and (used > limit or chars > max_chars):
                    break
                penalty = ((used - target) / limit) ** 2
                if end < len(words) and not words[end - 1].endswith((".", ",", "!", "?", ":", ";", ")", "”", "￥")):
                    penalty += 0.12
                total = cost + penalty
                if end not in reached or total < reached[end][0]:
                    reached[end] = (total, start)
        best.append(reached)
    end, lines = len(words), []
    for reached in reversed(best[1:]):
        start = reached[end][1]
        lines.append(" ".join(words[start:end]))
        end = start
    return lines[::-1]
