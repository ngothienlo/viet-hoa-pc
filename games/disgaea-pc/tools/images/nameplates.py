"""Bảng tên người nói trong cảnh truyện: file con 94 của `START.DAT`.

Ảnh 256×2048, 32 bit. Mỗi hàng cao 32 điểm ảnh là một tên, canh giữa. Hàng = số trong lệnh `08`
của lời thoại trừ 1 (xem `gametext.NAMEPLATES`). Chữ gốc cùng kiểu với `NEW_FONT`, màu trắng, bóng
đen, nên ghép lại từ chính font đó. Tên riêng không đổi thì giữ nguyên hàng gốc.
"""

from __future__ import annotations

import struct

import game_letters
from glyphs import Composer
from PIL import Image, ImageChops, ImageFilter

FILE = 94
WIDTH, ROW = 256, 32
SCALE = 0.72
BASELINE = 25  # chân chữ trong mỗi hàng

NAMES = {
    2: "Ma quý tộc", 6: "Đội Prinny", 7: "Ác ma điệu đà", 9: "Trùm Phụ", 10: "Chị Cả Prinny",
    11: "Bé thiên thần", 12: "Đại Thiên Thần", 14: "Thiên thần khó tính", 18: "Ác ma tham lam",
    20: "Ác ma nhí", 21: "Con trai Hoggmeiser", 22: "Ma quý tộc", 23: "Cha của Laharl",
    25: "Nữ ác ma quyến rũ", 27: "Ác ma gan dạ", 34: "Ma Vương", 37: "Ác ma hiểm độc", 38: "Chàng điển trai",
    43: "Tướng Carter", 44: "Gã mắt sắc", 48: "Phi hành gia", 49: "Lính EDF", 55: "Flonne sa ngã",
    57: "Laharl Giả", 58: "Etna hồi nhỏ", 61: "Flonne Hắc Ám", 62: "Sầu Riêng Đen",
}  # fmt: skip


def draw(data: bytes, composer: Composer) -> bytes:
    """Nhận file con gốc, trả file đã vẽ tên Việt."""
    width, height, kind = struct.unpack_from("<HHH", data)
    if (width, height, kind) != (WIDTH, 2048, 3):
        raise SystemExit("Ảnh bảng tên không đúng cỡ đã biết.")
    image = Image.frombytes("RGBA", (width, height), data[16 : 16 + width * height * 4])
    plates = []
    for number, name in NAMES.items():
        letters, base = game_letters.line(name, composer)
        size = (min(WIDTH - 6, round(letters.width * SCALE)), round(letters.height * SCALE))
        letters = letters.resize(size, Image.Resampling.LANCZOS)
        row = Image.new("L", (WIDTH, ROW))
        row.paste(letters, ((WIDTH - size[0]) // 2, BASELINE - round(base * SCALE)))
        shadow = Image.new("L", row.size)
        shadow.paste(row, (1, 1))
        shadow = shadow.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.6))
        plate = Image.merge("RGBA", (row, row, row, ImageChops.lighter(row, shadow)))
        top = (number - 1) * ROW
        # Nét chữ gốc lấn một điểm ảnh sang hàng trên và hàng dưới.
        image.paste((0, 0, 0, 0), (0, max(0, top - 1), WIDTH, top + ROW + 1))
        plates.append((plate, top))
    for plate, top in plates:
        image.paste(plate, (0, top))
    return data[:16] + image.tobytes() + data[16 + width * height * 4 :]
