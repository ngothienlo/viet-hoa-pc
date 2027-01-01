"""Vẽ 134 chữ Việt vào trang 6 của `NEW_FONT`, tại ô của các chữ Kanji mượn mã."""

from __future__ import annotations

import struct

from glyphs import CELL, COLUMNS, PER_PAGE, TOP, Composer, charset
from PIL import Image

PAGE = (1024, 2048)
TARGET = 6


class Font:
    def __init__(self, ffm: bytes, pages: dict[int, bytes]):
        count = struct.unpack_from("<H", ffm)[0]
        codes = [ffm[16 + 4 * i : 20 + 4 * i][::-1].rstrip(b"\0").decode("utf-8") for i in range(count)]
        self.index = {char: i for i, char in enumerate(codes)}
        self.heads = {number: data[:16] for number, data in pages.items()}
        self.pages = {number: Image.frombytes("RGBA", PAGE, data[16:]) for number, data in pages.items()}

    def _where(self, char: str) -> tuple[int, tuple[int, int, int, int]]:
        page, cell = divmod(self.index[char], PER_PAGE)
        x, y = cell % COLUMNS * CELL, cell // COLUMNS * CELL + TOP
        return page + 1, (x, y, x + CELL, y + CELL)

    def cell(self, char: str) -> Image.Image:
        page, box = self._where(char)
        return self.pages[page].crop(box).getchannel("A")

    def put(self, char: str, alpha: Image.Image) -> None:
        page, box = self._where(char)
        if page != TARGET:
            raise SystemExit(f"Ô của {char} không nằm ở trang {TARGET} của font.")
        white = Image.new("L", alpha.size, 255)
        image = Image.merge("RGBA", (white, white, white, alpha))
        # Điểm trong suốt của font gốc có màu đen.
        clear = Image.new("RGBA", alpha.size)
        self.pages[page].paste(Image.composite(image, clear, alpha.point(lambda v: 255 if v else 0)), box)

    def save(self, number: int) -> bytes:
        return self.heads[number] + self.pages[number].tobytes()


def composer(ffm: bytes, page1: bytes, page6: bytes) -> Composer:
    """Bộ ghép chữ Việt lấy nét từ font gốc, dùng cho ảnh vẽ bằng cùng kiểu chữ."""
    return Composer(Font(ffm, {1: page1, TARGET: page6}).cell)


def build(ffm: bytes, page1: bytes, page6: bytes, donors: str):
    """Trả (trang 6 đã vẽ, danh sách (chữ mượn, chữ gốc, dời dọc, cộng bề rộng) cho exe)."""
    font = Font(ffm, {1: page1, TARGET: page6})
    maker = Composer(font.cell)
    table = []
    for char, donor in zip(charset(), donors, strict=True):
        glyph = maker.glyph(char)
        font.put(donor, glyph.image)
        table.append((donor, glyph.base, glyph.offset, glyph.extra))
    return font.save(TARGET), table
