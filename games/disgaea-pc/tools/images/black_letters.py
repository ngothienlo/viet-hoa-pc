"""Ghép chữ Việt cho Arial Black, font của các nhãn gốc trong game.

`ariblk.ttf` của Windows có đủ chữ La-tinh nhưng thiếu ơ, ư, dấu hỏi, dấu nặng và chữ hai dấu. Ở
đây lấy dấu từ nét của chính font: móc của ơ, ư từ dấu phẩy trên, dấu hỏi từ phần trên của «?»,
dấu nặng từ dấu chấm. Nhãn gốc còn có nét kéo nhọn ở chân chữ đầu và ở đầu các nét sổ; `spikes`
vẽ lại nét đó.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache

import picture
from PIL import Image, ImageChops, ImageDraw

ACUTE, GRAVE, HOOK, TILDE, DOT = "́", "̀", "̉", "̃", "̣"
CIRCUMFLEX, BREVE, HORN = "̂", "̆", "̛"
SPACING = {ACUTE: "´", GRAVE: "`", TILDE: "˜"}
FOOT = set("BDĐEFHIKLMNPRT")  # chữ hoa có nét sổ bên trái để kéo nhọn xuống
TOP = set("bdđhklt")  # chữ thường có nét sổ cao để kéo nhọn lên
LOW = set("rnmp")  # chữ thấp có đầu nét sổ hơi nhọn


@lru_cache(maxsize=None)
def _missing(name: str, size: int) -> bytes:
    return bytes(picture.font(name, size).getmask("\uffff"))


@lru_cache(maxsize=None)
def _glyph(char: str, size: int, name: str) -> Image.Image | None:
    """Ảnh alpha của một chữ, chân chữ ở hàng `size`, lề trái `size // 4`. None nếu font không có."""
    face = picture.font(name, size)
    if bytes(face.getmask(char)) == _missing(name, size):
        return None
    image = Image.new("L", (round(face.getlength(char)) + size // 2, 2 * size))
    ImageDraw.Draw(image).text((size // 4, size), char, font=face, fill=255, anchor="ls")
    return image


def _cut(char: str, size: int, name: str, scale_x: float, scale_y: float, top_part: float = 1) -> Image.Image:
    """Một dấu cắt sát nét, thu theo tỉ lệ."""
    image = _glyph(char, size, name)
    image = image.crop(image.getbbox())
    image = image.crop((0, 0, image.width, round(image.height * top_part)))
    image = image.crop(image.getbbox())
    target = (max(1, round(image.width * scale_x)), max(1, round(image.height * scale_y)))
    return image.resize(target, Image.Resampling.LANCZOS)


def _stamp(canvas: Image.Image, mark: Image.Image, x: float, y: float) -> None:
    layer = Image.new("L", canvas.size)
    layer.paste(mark, (round(x), round(y)))
    canvas.paste(ImageChops.lighter(canvas, layer))


@lru_cache(maxsize=None)
def letter(char: str, size: int, name: str = picture.BLACK) -> Image.Image:
    """Một chữ, cùng hệ tọa độ với `_glyph`."""
    ready = _glyph(char, size, name)
    if ready is not None:
        return ready
    parts = unicodedata.normalize("NFD", char)
    base, marks = parts[0], parts[1:]
    tone = next((mark for mark in marks if mark in (ACUTE, GRAVE, HOOK, TILDE, DOT)), None)
    shape = next((mark for mark in marks if mark in (CIRCUMFLEX, BREVE)), None)
    if base == "i" and tone != DOT:
        base = "ı"
    plain = _glyph(base, size, name)
    body = plain.getbbox()
    image = (_glyph(unicodedata.normalize("NFC", base + shape), size, name) if shape else plain).copy()
    middle = (body[0] + body[2]) / 2
    gap = size * 0.035
    if HORN in marks:
        horn = _cut("’", size, name, 0.78, 0.72)
        wide = Image.new("L", (image.width + horn.width // 2, image.height))
        wide.paste(image)
        image = wide
        # Móc bám vào góc phải trên; chữ «u» bám vào nét sổ phải, chữ «o» lùi vào một chút.
        inset = 0.42 if base in "uU" else 0.62
        _stamp(image, horn, body[2] - horn.width * inset, body[1] - horn.height * 0.42)
    if tone == DOT:
        dot = _cut(".", size, name, 0.85, 0.85)
        _stamp(image, dot, middle - dot.width / 2, size + size * 0.07)
    elif tone:
        if tone == HOOK:
            mark = _cut("?", size, name, 0.44, 0.4, 0.7)
        else:
            mark = _cut(SPACING[tone], size, name, 0.95, 0.9)
        top = image.getbbox()[1] if shape else body[1]
        if shape == CIRCUMFLEX and tone != TILDE:
            # Chữ hai dấu: dấu thanh nằm bên phải, gối lên vai dấu mũ.
            mark = mark.resize((round(mark.width * 0.85), round(mark.height * 0.85)), Image.Resampling.LANCZOS)
            _stamp(image, mark, middle + size * 0.13, top - mark.height * 0.62)
        elif shape:
            # Dấu thanh của «ă» nằm giữa, ngay trên dấu trăng.
            mark = mark.resize((round(mark.width * 0.85), round(mark.height * 0.8)), Image.Resampling.LANCZOS)
            _stamp(image, mark, middle - mark.width / 2, top - mark.height - gap * 0.4)
        else:
            _stamp(image, mark, middle - mark.width / 2, top - mark.height - gap)
    return image


def _spike(image: Image.Image, char: str, size: int, first: bool, amount: float) -> None:
    """Kéo nhọn góc chữ như nhãn gốc."""
    plain = unicodedata.normalize("NFD", char)[0]
    draw = ImageDraw.Draw(image)
    solid = image.point(lambda value: 255 if value > 128 else 0)
    if first and plain in FOOT or first and char == "Đ":
        row = solid.crop((0, size - 2, image.width, size - 1)).getbbox()
        if row:
            stem = min(row[2] - row[0], size * 0.24)
            x = row[0]
            drop = size * 0.22 * amount
            bend = (x + stem * 0.35, size + drop * 0.35)
            draw.polygon([(x, size - 2), (x + stem, size - 2), bend, (x, size + drop)], fill=255)
    elif char in TOP or char in LOW:
        box = solid.getbbox()
        row = solid.crop((0, box[1] + 1, image.width, box[1] + 2)).getbbox()
        if row:
            left, right = row[0], min(row[2], row[0] + round(size * 0.24))
            if char in LOW:  # hàng cao nhất là vòm chữ; đầu nét sổ nằm ở mép trái
                left = box[0]
                right = left + round(size * 0.2)
                column = solid.crop((left + 1, 0, left + 2, image.height)).getbbox()
                box = (box[0], column[1], box[2], box[3])
            rise = size * (0.16 if char in TOP else 0.1) * amount
            base = box[1] + 2
            bend = (left + (right - left) * 0.45, box[1] - rise * 0.3)
            draw.polygon([(left, base), (right, base), bend, (left, box[1] - rise)], fill=255)


def draw(
    text: str, size: int, spikes: float = 0, tracking: float = 0, name: str = picture.BLACK
) -> tuple[Image.Image, int]:
    """Trả (ảnh alpha cắt sát chữ, hàng chân chữ). `tracking` là độ giãn chữ, tính theo cỡ chữ."""
    face = picture.font(name, size)
    canvas = Image.new("L", (round(size * (len(text) + 1) * (1.1 + max(tracking, 0))), 2 * size))
    x, first = float(size // 4), True
    for char in text:
        if char == " ":
            x += face.getlength(" ") + tracking * size
            first = True
            continue
        image = letter(char, size, name)
        if spikes:
            image = image.copy()
            _spike(image, char, size, first, spikes)
        _stamp(canvas, image, x - size // 4, 0)
        x += image.width - size // 2 + tracking * size
        first = False
    box = canvas.getbbox()
    return canvas.crop(box), size - box[1]
