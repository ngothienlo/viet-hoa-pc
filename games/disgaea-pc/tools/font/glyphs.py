"""Ghép 134 chữ Việt từ nét của font `NEW_FONT` trong game.

Ô chữ 40×40. Thân chữ và các dấu sắc, huyền, ngã, mũ lấy nguyên từ font gốc. Dấu hỏi, nặng,
trăng, móc và gạch của đ không có trong font, nên vẽ ở cỡ 8 lần rồi thu nhỏ.

Trong ô: chữ thường cao từ hàng 15 tới 37, chữ hoa từ hàng 7 tới 37. Chữ nặng được vẽ cao hơn
5 điểm ảnh, chữ hai dấu trên vẽ thấp hơn 2 điểm ảnh, để dấu không tràn ô. Game bù lại bằng
`offset` (xem `exe_patch.py`).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw

CELL = 40
COLUMNS = 25
ROWS = 51
PER_PAGE = COLUMNS * ROWS
TOP = 4  # Game cộng 4 vào tọa độ y của mọi ô.
SCALE = 8

TONES = {"́": "sac", "̀": "huyen", "̉": "hoi", "̃": "nga", "̣": "nang"}
SHAPES = {"̂": "mu", "̆": "trang", "̛": "moc"}
VOWELS = "aăâeêioôơuưy"


def charset() -> str:
    """134 chữ: nguyên âm có dấu và đ, chữ thường rồi chữ hoa. Thứ tự này gắn với mã mượn."""
    lower = []
    for vowel in VOWELS:
        if vowel not in "aeiouy":
            lower.append(vowel)
        lower += [unicodedata.normalize("NFC", vowel + tone) for tone in TONES]
    lower.append("đ")
    return "".join(lower) + "".join(lower).upper()


@dataclass(frozen=True)
class Glyph:
    image: Image.Image  # kênh alpha, 40×40
    base: str  # chữ ASCII để lấy bề rộng
    offset: int  # số điểm ảnh game phải dời xuống khi vẽ
    extra: int  # cộng thêm vào bề rộng của `base`


def _bbox(image: Image.Image):
    return image.point(lambda value: 255 if value > 24 else 0).getbbox()


def _shift(image: Image.Image, dx: int, dy: int) -> Image.Image:
    out = Image.new("L", (CELL, CELL))
    out.paste(image, (dx, dy))
    return out


def _add(*images: Image.Image) -> Image.Image:
    out = images[0]
    for image in images[1:]:
        out = ImageChops.lighter(out, image)
    return out


class Composer:
    def __init__(self, cell):
        """`cell(chữ)` trả kênh alpha 40×40 của một chữ trong font gốc."""
        self.cell = cell
        self.marks = {
            "sac": self._mark("ó"),
            "huyen": self._mark("ò"),
            "nga": self._mark("õ"),
            "mu": self._mark("ô"),
            "hoi": self._draw_hook(),
            "trang": self._draw_breve(),
        }

    def _mark(self, char: str) -> Image.Image:
        top = self.cell(char).crop((0, 0, CELL, 14))
        return top.crop(_bbox(top))

    @staticmethod
    def _canvas(width: int, height: int):
        image = Image.new("L", (width * SCALE, height * SCALE))
        return image, ImageDraw.Draw(image)

    @staticmethod
    def _down(image: Image.Image) -> Image.Image:
        return image.resize((image.width // SCALE, image.height // SCALE), Image.Resampling.BOX)

    def _draw_hook(self) -> Image.Image:
        image, draw = self._canvas(8, 9)
        s = SCALE
        draw.arc((0.8 * s, 0.3 * s, 7.2 * s, 6.1 * s), 190, 90, fill=255, width=int(1.9 * s))
        draw.line((4 * s, 4.3 * s, 4 * s, 8.4 * s), fill=255, width=int(1.9 * s))
        return self._down(image)

    def _draw_breve(self) -> Image.Image:
        image, draw = self._canvas(14, 7)
        s = SCALE
        draw.arc((1 * s, -6 * s, 13 * s, 6.3 * s), 8, 172, fill=255, width=int(2.1 * s))
        return self._down(image)

    def _dot(self, cx: float, cy: float, radius: float = 2.3) -> Image.Image:
        image, draw = self._canvas(CELL, CELL)
        s = SCALE
        draw.ellipse(((cx - radius) * s, (cy - radius) * s, (cx + radius) * s, (cy + radius) * s), fill=255)
        return self._down(image)

    def _horn(self, x: float, y: float, upper: bool) -> Image.Image:
        """Móc của ơ, ư: nét cong từ thân chữ đi lên bên phải. (x, y) là chỗ móc chạm thân."""
        image, draw = self._canvas(CELL, CELL)
        s = SCALE
        r = 4.6 if upper else 4.0
        width = 2.6 if upper else 2.3
        box = (x - r, y - 2 * r, x + r, y)
        draw.arc(tuple(int(v * s) for v in box), 335, 90, fill=255, width=int(width * s))
        return self._down(image)

    def _body(self, letter: str) -> Image.Image:
        if letter == "i":
            image = self.cell("í").copy()
            image.paste(0, (0, 0, CELL, 15))
            return image
        return self.cell(letter)

    @staticmethod
    def _squeeze(body: Image.Image, top: int, bottom: int) -> Image.Image:
        """Ép thân chữ theo chiều dọc vào các hàng [top, bottom)."""
        box = _bbox(body)
        part = body.crop((0, box[1], CELL, box[3])).resize((CELL, bottom - top), Image.Resampling.BICUBIC)
        out = Image.new("L", (CELL, CELL))
        out.paste(part, (0, top))
        return out

    def _place(self, name: str, center: float, top: int, height: int | None = None) -> Image.Image:
        mark = self.marks[name]
        if height is not None and height != mark.height:
            mark = mark.resize((mark.width, height), Image.Resampling.BICUBIC)
        x = max(0, round(center - mark.width / 2))
        return _shift(mark, min(x, CELL - mark.width), top)

    def _stroke(self, letter: str) -> Glyph:
        image, draw = self._canvas(CELL, CELL)
        s = SCALE
        if letter == "d":
            box = (11, 9.2, 24.5, 11.4)
            body, extra = self.cell("d"), 1
        else:
            box = (0.5, 20.4, 15, 22.8)
            body, extra = _shift(self.cell("D"), 2, 0), 2
        draw.rectangle(tuple(v * s for v in box), fill=255)
        return Glyph(_add(body, self._down(image)), letter, 0, extra)

    def glyph(self, char: str) -> Glyph:
        if char in "đĐ":
            return self._stroke("d" if char == "đ" else "D")
        parts = unicodedata.normalize("NFD", char)
        letter = parts[0]
        shape = next((SHAPES[mark] for mark in parts[1:] if mark in SHAPES), None)
        tone = next((TONES[mark] for mark in parts[1:] if mark in TONES), None)
        upper = letter.isupper()
        low = tone == "nang"
        above = [name for name in (shape if shape != "moc" else None, tone if not low else None) if name]

        body = self._body(letter)
        box = _bbox(body)
        left, top, _right, bottom = box
        center = (box[0] + box[2]) / 2
        offset = 5 if low else 0
        if upper and above:
            # Chữ hoa có dấu trên: ép thấp như font gốc làm với À, Ê.
            top, bottom = (13, 37) if len(above) == 1 else (15, 39)
            if low:
                top, bottom, offset = 11, 33, 4
            if len(above) == 2:
                offset = -2
            body = self._squeeze(body, top, bottom)
        else:
            move = -offset
            if len(above) == 2:
                move, offset = 2, -2
            body = _shift(body, 0, move)
            top, bottom = top + move, bottom + move

        layers = [body]
        extra = 0
        if shape == "moc":
            right = _bbox(body)[2]
            if letter in "oO":
                layers.append(self._horn(right - (4.0 if upper else 3.2), top + (5.5 if upper else 4.2), upper))
            else:
                layers.append(self._horn(right - 0.8, top + (4.0 if upper else 3.0), upper))
            extra = 3 if upper else 3
        if len(above) == 1:
            name = above[0]
            height = self.marks[name].height
            if upper:
                height = min(height, 8)
            layers.append(self._place(name, center + (0.5 if name != "huyen" else -0.5), max(1, top - height - 1), height))
        elif len(above) == 2:
            shape_height = 5 if shape == "trang" else 6
            shape_top = top - shape_height - 1
            layers.append(self._place(above[0], center - (1.5 if shape == "mu" and tone != "nga" else 0), shape_top, shape_height))
            if tone == "nga":
                layers.append(self._place("nga", center, max(1, shape_top - 6), 5))
            elif shape == "trang":
                # Với ă, dấu thanh nằm giữa, ngay trên dấu trăng.
                lean = {"sac": 1.5, "huyen": -1.5}.get(tone, 0)
                height = min(8, shape_top - 2)
                layers.append(self._place(tone, center + lean, shape_top - height - 1, height))
            else:
                # Với â, ê, ô, dấu thanh nằm bên phải đỉnh mũ.
                layers.append(self._place(tone, center + 7, max(1, shape_top - 5), 8))
        if low:
            x = center if letter not in "yY" else center + (3 if letter == "y" else 0)
            layers.append(self._dot(x, 36.6))
        return Glyph(_add(*layers), letter, offset, extra)
