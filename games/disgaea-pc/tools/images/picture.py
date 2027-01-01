"""Vẽ chữ Việt cho ảnh: font có sẵn trong Windows, co cỡ chữ theo chỗ trống.

Font hệ thống lấy từ máy người chơi lúc tạo bản vá, không kèm theo repo. Riêng lời dẫn dùng
TeX Gyre Chorus (`fonts/`, giấy phép GUST), vì chữ gốc là Zapf Chancery mà Windows không có.
"""

from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
OWN_FONTS = Path(__file__).resolve().parent / "fonts"
CHANCERY = "texgyrechorus-mediumitalic.otf"  # cùng nét với Zapf Chancery: lời dẫn
SANS = "arialbd.ttf"  # Arial đậm: tên tập trong cảnh kết
BLACK = "ariblk.ttf"  # Arial Black: nhãn giao diện, «Next Episode»
SLANTED = "arialbi.ttf"  # Arial đậm nghiêng: số liệu sát thương
ITALIC = "timesi.ttf"  # Times nghiêng: thông báo lượt
HAND = "comicbd.ttf"  # Comic Sans đậm: bài hát Trăng Đỏ
NEEDED = (CHANCERY, SANS, BLACK, SLANTED, ITALIC, HAND)


def missing_fonts() -> list[str]:
    return [name for name in NEEDED if not _path(name).is_file()]


def _path(name: str) -> Path:
    own = OWN_FONTS / name
    return own if own.is_file() else FONTS / name


@lru_cache(maxsize=None)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(_path(name)), size)


def draw(
    text: str, name: str, size: int, scale_x: float = 1.0, stroke: int = 0, tracking: float = 0
) -> tuple[Image.Image, int]:
    """Trả (ảnh alpha cắt sát chữ, hàng của đường chân chữ trong ảnh đó).

    `tracking` là độ giãn giữa hai chữ, tính theo cỡ chữ.
    """
    face = font(name, size)
    image = Image.new("L", (round(face.getlength(text) + size * (2 + max(0, tracking) * len(text))), 3 * size))
    pen = ImageDraw.Draw(image)
    x = float(size)
    for piece in text if tracking else [text]:
        pen.text((x, 2 * size), piece, font=face, fill=255, anchor="ls", stroke_width=stroke)
        x += face.getlength(piece) + tracking * size
    box = image.getbbox()
    image = image.crop(box)
    if scale_x != 1:
        image = image.resize((max(1, round(image.width * scale_x)), image.height), Image.Resampling.LANCZOS)
    return image, 2 * size - box[1]


def thicken(image: Image.Image, radius: float) -> Image.Image:
    """Nở nét ra mọi phía, góc bo tròn."""
    out = image
    for ring in range(1, math.ceil(radius / 4) + 1):
        reach = radius * ring / math.ceil(radius / 4)
        for step in range(24):
            angle = math.tau * step / 24
            moved = Image.new("L", image.size)
            moved.paste(image, (round(reach * math.cos(angle)), round(reach * math.sin(angle))))
            out = ImageChops.lighter(out, moved)
    return out
