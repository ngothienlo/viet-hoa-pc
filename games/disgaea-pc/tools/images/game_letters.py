"""Ghép câu Việt từ nét của `NEW_FONT`, cho những ảnh có chữ cùng kiểu với font trong game."""

from __future__ import annotations

import random
import unicodedata

from glyphs import CELL, Composer
from PIL import Image, ImageChops, ImageDraw, ImageFilter

BASELINE = 37  # chân chữ trong ô 40×40 của font; chữ hoa cao 30
HEIGHT = CELL + 10
X_TOP = 15  # đầu chữ thường
TAILS = set("gpqy")
SPACE = 11
GAP = 4  # khoảng cách giữa hai chữ
STEMS = set("BDEFHIKLMNPRbdhiklmnpru")  # chữ có nét sổ ở mép trái


def ink(cell: Image.Image) -> tuple[int, int, int, int]:
    return cell.point(lambda value: 255 if value > 60 else 0).getbbox()


def line(
    text: str,
    composer: Composer,
    zoom: int = 1,
    bold: float = 0.8,
    spur: float = 0,
    rough: int = 0,
    gap: int = GAP,
) -> tuple[Image.Image, int]:
    """Trả (kênh alpha cắt sát hai bên, hàng chân chữ), phóng `zoom` lần.

    `spur` là nét chân nhỏ ở góc trái trên của nét sổ. `rough` khác 0 thì nét bị xé nhọn, số đó là
    mầm ngẫu nhiên để lần nào cũng ra cùng một hình.
    """
    margin = 12 * zoom if rough else 0
    size = ((CELL + gap) * len(text) * zoom + 2 * CELL * zoom, HEIGHT * zoom + 2 * margin)
    canvas = Image.new("L", size)
    chance = random.Random(rough)
    x = 6
    for char in text:
        if char == " ":
            x += SPACE
            continue
        glyph = None if char.isascii() else composer.glyph(char)
        cell = glyph.image if glyph else composer.cell(char)
        base = glyph.base if glyph else char
        # Font vẽ chữ có đuôi cao hơn để vừa ô; game dời xuống lúc hiện. Ở đây cũng dời như vậy.
        drop = X_TOP - ink(composer.cell(base))[1] if base in TAILS else glyph.offset if glyph else 0
        # Chừa chỗ theo thân chữ, không theo dấu, để «í» không bị giãn hơn «i».
        body, reach = ink(composer.cell(glyph.base) if glyph else cell), ink(cell)
        part = Image.new("L", size)
        big = cell.resize((CELL * zoom, CELL * zoom), Image.Resampling.BICUBIC) if zoom > 1 else cell
        at = ((x - body[0]) * zoom, drop * zoom + margin)
        part.paste(big, at)
        if spur and unicodedata.normalize("NFD", char)[0] in STEMS:
            _spur(part, at[0] + body[0] * zoom, zoom, spur, margin)
        if rough:
            _tear(part, zoom, margin, chance)
        canvas = ImageChops.lighter(canvas, part)
        x += max(body[2], reach[2] - 2) - body[0] + gap
    if bold:
        canvas = ImageChops.blend(canvas, canvas.filter(ImageFilter.MaxFilter(2 * (zoom // 2) + 3)), bold)
    box = canvas.getbbox()
    return canvas.crop((box[0], 0, box[2], canvas.height)), BASELINE * zoom + margin


def _spur(part: Image.Image, left: int, zoom: int, amount: float, margin: int) -> None:
    """Thêm nét chân hình nêm ở đầu nét sổ trái."""
    column = part.crop((left + zoom, 0, left + 2 * zoom, part.height)).point(lambda v: 255 if v > 128 else 0)
    # Chữ có dấu phía trên: lấy đoạn liền dài nhất, đó là nét sổ.
    runs, start = [], None
    data = column.resize((1, column.height)).tobytes()
    for y, value in enumerate(data + b"\0"):
        if value and start is None:
            start = y
        elif not value and start is not None:
            runs.append((y - start, start))
            start = None
    if not runs:
        return
    length, top = max(runs)
    if length < 10 * zoom:
        return
    reach, thick = 3.2 * zoom * amount, 4.2 * zoom
    right = left + 2 * zoom
    wedge = [(left - reach, top + 0.4 * zoom), (right, top), (right, top + thick), (left, top + thick)]
    ImageDraw.Draw(part).polygon(wedge, fill=255)


def _tear(part: Image.Image, zoom: int, margin: int, chance: random.Random) -> None:
    """Kéo nhọn đầu và chân các nét sổ, kiểu chữ của chế độ Etna. Nét cong để nguyên, vì thêm nét
    nhọn dưới nét cong trông như dấu nặng."""
    solid = part.point(lambda value: 255 if value > 128 else 0)
    pen = ImageDraw.Draw(part)
    deep = 6 * zoom
    for level, sign in ((BASELINE * zoom + margin - 2 * zoom, 1), (solid.getbbox()[1] + 2 * zoom, -1)):
        data = solid.crop((0, level, solid.width, level + 1)).tobytes()
        inner = solid.crop((0, level - sign * deep, solid.width, level - sign * deep + 1)).tobytes()
        start = None
        for x, value in enumerate(data + b"\0"):
            if value and start is None:
                start = x
            elif not value and start is not None:
                width = x - start
                straight = sum(1 for v in inner[start:x] if v) >= width * 0.85
                if 2 * zoom <= width <= 8 * zoom and straight:
                    reach = (chance.uniform(4, 10) if sign > 0 else chance.uniform(3, 6)) * zoom * sign
                    tip = start + width * chance.choice((0.1, 0.3, 0.85))
                    pen.polygon([(start, level), (x, level), (tip, level + reach)], fill=255)
                start = None


def roughen(letters: Image.Image, zoom: int, seed: int) -> Image.Image:
    """Làm mép nét sần như bị gặm."""
    chance = random.Random(seed)
    small = Image.new("L", (letters.width // (2 * zoom) + 2, letters.height // (2 * zoom) + 2))
    small.putdata([chance.randrange(70, 186) for _ in range(small.width * small.height)])
    noise = small.resize(letters.size, Image.Resampling.BICUBIC)
    soft = letters.filter(ImageFilter.GaussianBlur(zoom * 0.9))
    return ImageChops.subtract(soft, noise, 1, 0).point(lambda value: min(255, value * 6))
