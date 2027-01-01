"""Nhãn giao diện vẽ sẵn trong các file con ảnh của `START.DAT`.

Header 16 byte: rộng, cao, kiểu. Kiểu 3 là 32 bit, thứ tự xanh, lục, đỏ, alpha. Kiểu 16 là 4 bit
kèm bảng 16 màu. Khung của từng nhãn do exe giữ, nên chữ Việt phải nằm trong khung cũ: rộng quá thì
ép ngang, vẫn không vừa thì giảm cỡ. Chữ cũ được xóa bằng màu nền ngay hai bên khung, từng hàng.

Nhãn gốc là Arial Black kéo nhọn, viền đen, màu chuyển theo hàng. Dáng chữ lấy từ `black_letters`,
màu đọc thẳng từ chữ gốc từng hàng, để nhãn Việt cùng kiểu với những nhãn không dịch bên cạnh.
Tên viết tắt của chỉ số (HP, ATK, LV, EXP…) giữ nguyên như trong lời hướng dẫn.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

import black_letters
import numpy as np
import picture
from PIL import Image, ImageFilter

Box = tuple[int, int, int, int]
Color = tuple[int, int, int]
ZOOM = 4
PURE = (255, 255, 255)


@dataclass(frozen=True)
class Style:
    size: int  # cỡ chữ; chữ hoa Arial Black cao 0,716 cỡ chữ
    color: str = "ink"  # "ink", "light": đọc màu từng hàng từ chữ gốc; hoặc mã màu «#rrggbb»
    edge: Color | None = (0, 0, 0)
    stroke: float = 2
    font: str = picture.BLACK
    spikes: float = 0.8  # độ dài nét kéo nhọn
    stretch: float = 1.0  # bề ngang so với font gốc
    squeeze: float = 0.66  # bề ngang hẹp nhất trước khi phải giảm cỡ
    tracking: float = -0.045
    shadow: int = 0  # độ lệch của bóng đổ
    bolder: float = 0  # dày thêm cho font nét mảnh


@dataclass(frozen=True)
class Label:
    box: Box  # khung chữ cũ, gồm cả viền
    text: str
    base: int  # hàng chân chữ
    style: Style
    width: int = 0  # bề rộng cho phép nếu rộng hơn khung cũ
    center: bool = False
    right: bool = False
    fill: str = "both"  # xóa chữ cũ: "both" nối màu hai bên, "right" lấy màu bên phải, "clear" trong suốt


GOLD = Style(17)
MENU = Style(25)
PANEL = Style(18)
SMALL = Style(15, stroke=1.7, spikes=0.6)
TINY = Style(12, stroke=1.6, spikes=0)
START = Style(23, stroke=2.6, shadow=3)
ELEMENT = Style(17, stroke=1.9, shadow=2)
SILVER = Style(29, "light", stroke=3)
BUBBLE = Style(29, "#ffffff", None, 0, spikes=0, squeeze=0.6)
HIT = Style(33, "#ffffff", stroke=2, font=picture.SLANTED, spikes=0, tracking=0)
TITLE = Style(29, "#ffffff", (50, 50, 50), 0.8, picture.ITALIC, 0, 1, 0.75, 0.09, 0, 0.45)
METAL = Style(27, "light", (34, 34, 34), 3, spikes=0, stretch=1.3, tracking=0.16)


def _row(number: int, *labels: tuple[int, int, str]) -> tuple[Label, ...]:
    """Một hàng của file con 74, mỗi hàng cao 24 điểm ảnh."""
    top = 24 * number
    return tuple(Label((x0, top, x1, top + 24), text, top + 17, GOLD, fill="right") for x0, x1, text in labels)


MENU_BASES = (29, 72, 115, 157, 200, 243, 284, 326)


def _menu(number: int, text: str, x1: int) -> Label:
    base = MENU_BASES[number]
    return Label((36, base - 25, x1, base + 9), text, base, MENU, 172)


def _element(y: int, text: str, x1: int) -> Label:
    return Label((424, y, x1, y + 22), text, y + 16, ELEMENT, 50, fill="right")


def _state(y: int, text: str) -> Label:
    return Label((427, y, 460, y + 17), text, y + 14, TINY, 46)


LABELS: dict[int, tuple[Label, ...]] = {
    74: (
        *_row(0, (3, 44, "Thoát"), (50, 104, "Vào"), (110, 212, "Bỏ qua")),
        *_row(1, (3, 107, "Đổi người")),
        *_row(2, (2, 72, "Đổi"), (74, 122, "Xếp"), (127, 208, "Tháo")),
        *_row(3, (3, 66, "Nghe"), (74, 116, "Mua"), (122, 193, "Hủy")),
        *_row(4, (3, 44, "Phát"), (50, 177, "Đặt làm BGM"), (183, 250, "Lặp lại")),
        *_row(5, (3, 61, "Thử")),
        *_row(6, (3, 88, "Chữa hết")),
        *_row(7, (3, 111, "Nhận quà")),
        *_row(8, (3, 55, "Xong")),
    ),
    77: (
        Label((0, 0, 544, 153), "Thông qua", 116, Style(128, "#000000", PURE, 4, spikes=1), center=True, fill="clear"),
        Label((0, 153, 668, 320), "Bác bỏ", 272, Style(158, "#000000", (255, 0, 0), 4, spikes=1), center=True, fill="clear"),
        Label((0, 320, 284, 361), "Nghị viện Hắc ám", 350, Style(32, "#000000", PURE, 3), fill="clear"),
        Label((548, 13, 632, 51), "Chống!", 41, BUBBLE, center=True, fill="right"),
        Label((643, 13, 727, 51), "Thuận!", 41, BUBBLE, center=True, fill="right"),
        Label((9, 375, 128, 402), "Thanh thưởng", 393, Style(18, "#ffffff"), 150),
        Label((313, 367, 364, 399), "Thuận", 392, Style(24, edge=PURE), 100),
        Label((475, 367, 582, 400), "Chống", 392, Style(24, edge=PURE)),
    ),
    79: (
        Label((166, 13, 250, 40), "Thưởng", 33, Style(24), 100),
        Label((57, 62, 160, 87), "Nhân vật", 81, PANEL),
        Label((47, 274, 200, 315), "Chuỗi đòn", 304, SILVER, fill="clear"),
        Label((47, 315, 254, 356), "Combo màu", 345, SILVER, fill="clear"),
    ),
    82: (
        Label((15, 69, 55, 87), "Độ hiếm", 82, TINY, 58),
        Label((15, 110, 48, 129), "Cư dân", 124, TINY, 58),
        Label((14, 160, 88, 179), "Túi đồ", 174, SMALL),
        Label((89, 160, 181, 179), "Kho đồ", 174, SMALL),
    ),
    83: (Label((29, 8, 202, 40), "Vật phẩm lên cấp", 32, Style(24), 200),),
    85: (
        _menu(0, "Vật phẩm", 100),
        _menu(1, "Trang bị", 115),
        _menu(2, "Chỉ số", 128),
        _menu(3, "Sắp xếp", 181),
        _menu(4, "Trợ giúp", 102),
        _menu(5, "Cài đặt", 151),
        _menu(6, "Thoát", 97),
        _menu(7, "Lưu", 108),
    ),
    88: (
        Label((21, 1, 74, 22), "TÊN", 15, SMALL),
        Label((127, 50, 187, 71), "NGHỀ", 65, SMALL),
        Label((129, 105, 189, 123), "Phản đòn", 118, TINY, 66),
        Label((299, 3, 448, 28), "Thông thạo vũ khí", 21, PANEL, 200),
        Label((301, 240, 382, 263), "Tư chất", 257, PANEL, 90),
        _element(253, "Hỏa", 470),
        _element(278, "Phong", 478),
        _element(303, "Băng", 462),
        _state(369, "ĐỘC"),
        _state(390, "NGỦ"),
        _state(411, "LIỆT"),
        _state(432, "QUÊN"),
        _state(452, "NHỤT"),
    ),
    89: (
        Label((22, 164, 85, 188), "Sư phụ", 179, SMALL),
        Label((22, 216, 77, 240), "Đệ tử", 231, SMALL),
    ),
    90: (Label((36, 24, 134, 55), "Hụt", 47, METAL, center=True, fill="clear"),),
    92: (
        Label((129, 334, 287, 375), "SÁT THƯƠNG", 367, HIT, fill="clear"),
        Label((320, 334, 488, 375), "ĐÒN ĐÁNH", 367, HIT, fill="clear"),
        Label((0, 382, 116, 420), "TỔNG", 413, HIT, right=True, fill="clear"),
    ),
    93: (
        Label((14, 18, 118, 50), "Bắt đầu", 44, START),
        Label((14, 50, 122, 82), "Chơi tiếp", 76, START),
        Label((14, 82, 118, 119), "Cài đặt", 108, START),
    ),
    14: (
        Label((0, 0, 248, 30), "LƯỢT CỦA TA", 24, TITLE, fill="clear"),
        Label((0, 30, 248, 60), "LƯỢT CỦA ĐỊCH", 54, TITLE, fill="clear"),
        Label((0, 60, 207, 90), "THẤT BẠI", 84, TITLE, fill="clear"),
        Label((0, 90, 248, 120), "BẮT ĐẦU", 114, TITLE, fill="clear"),
        Label((0, 120, 248, 150), "HOÀN THÀNH", 144, TITLE, fill="clear"),
        Label((0, 150, 64, 180), "THẮNG", 174, TITLE, fill="clear"),
        Label((65, 150, 188, 180), "HÒA", 174, TITLE, fill="clear"),
        Label((189, 150, 250, 180), "lượt", 174, TITLE, fill="clear"),
        Label((0, 180, 99, 210), "THUA", 204, TITLE, fill="clear"),
        Label((101, 180, 218, 210), "ĐẤU", 204, TITLE, fill="clear"),
    ),
}  # fmt: skip


def _letters(text: str, style: Style, size: int) -> tuple[Image.Image, int]:
    if style.font == picture.BLACK:
        return black_letters.draw(text, size, style.spikes, style.tracking)
    return picture.draw(text, style.font, size, stroke=round(style.bolder * ZOOM), tracking=style.tracking)


def _render(text: str, style: Style, width: int, above: int) -> tuple[Image.Image, Image.Image, int]:
    """Trả (ruột chữ, chữ kèm viền, hàng chân chữ) ở cỡ thật; vẽ phóng to rồi thu lại.

    `above` là số hàng được phép nằm trên chân chữ. Chữ có hai tầng dấu cao hơn thì ép dọc.
    """
    pad = int(style.stroke + 1)
    room = (width - 2 * pad) * ZOOM
    size = style.size
    while True:
        image, base = _letters(text, style, size * ZOOM)
        if image.width * style.squeeze <= room or size <= 7:
            break
        size -= 1
    across = min(room, round(image.width * style.stretch))
    tall = max(ZOOM, (above - int(style.stroke + 0.5)) * ZOOM)
    ratio = min(1, tall / base)
    image = image.resize((across, max(1, round(image.height * ratio))), Image.Resampling.LANCZOS)
    base = round(base * ratio)
    # Chân chữ rơi đúng vào ranh giới một hàng điểm ảnh.
    upper = -(-base // ZOOM) * ZOOM
    lower = -(-(image.height - base) // ZOOM) * ZOOM
    body = Image.new("L", (-(-across // ZOOM) * ZOOM + 2 * pad * ZOOM, upper + lower + 2 * pad * ZOOM))
    body.paste(image, (pad * ZOOM, pad * ZOOM + upper - base))
    edge = picture.thicken(body, style.stroke * ZOOM)
    small = (body.width // ZOOM, body.height // ZOOM)
    return body.resize(small, Image.Resampling.BOX), edge.resize(small, Image.Resampling.BOX), pad + upper // ZOOM


def _row_colors(image: Image.Image, label: Label) -> list[Color]:
    """Màu ruột chữ gốc ở từng hàng của khung. Hàng không có chữ lấy màu hàng gần nhất."""
    if label.style.color.startswith("#"):
        value = bytes.fromhex(label.style.color[1:])
        return [tuple(value)] * (label.box[3] - label.box[1])
    pixels = np.asarray(image.crop(label.box)).astype(int)
    color, alpha = pixels[..., :3], pixels[..., 3]
    high, low = color.max(axis=2), color.min(axis=2)
    ink = (alpha > 250) & (high > 150) & (high - low > 60) if label.style.color == "ink" else (alpha > 250) & (low > 90)
    # Hàng đầu và hàng cuối của chữ lẫn màu viền, nên bỏ.
    rows = [y for y in range(len(ink)) if ink[y].sum() >= 3][1:-1]
    known = {y: np.median(color[y][ink[y]], axis=0) for y in rows}
    if not known:
        raise SystemExit(f"Không đọc được màu chữ gốc của nhãn «{label.text}».")
    return [tuple(int(v) for v in known[min(known, key=lambda have: abs(have - y))]) for y in range(len(ink))]


def _ink_left(image: Image.Image, label: Label) -> int:
    """Cột đầu tiên có ruột chữ gốc, để chữ Việt bắt đầu đúng chỗ đó."""
    pixels = np.asarray(image.crop(label.box)).astype(int)
    color, alpha = pixels[..., :3], pixels[..., 3]
    ink = (alpha > 250) & (color.max(axis=2) > 150) & (color.max(axis=2) - color.min(axis=2) > 60)
    columns = np.nonzero(ink.sum(axis=0) >= 2)[0]
    return label.box[0] + int(columns[0]) if len(columns) else label.box[0]


def _erase(image: Image.Image, box: Box, fill: str) -> None:
    """Mỗi hàng: nối màu từ điểm ngay bên trái sang điểm ngay bên phải khung."""
    x0, y0, x1, y1 = box
    if fill == "clear":
        image.paste((0, 0, 0, 0), box)
        return
    left = image.crop((max(x0 - 1, 0), y0, max(x0 - 1, 0) + 1, y1)) if x0 else None
    right = image.crop((x1, y0, x1 + 1, y1)) if x1 < image.width else None
    left, right = (right, right) if fill == "right" else (left or right, right or left)
    size = (x1 - x0, y1 - y0)
    ramp = Image.linear_gradient("L").rotate(90).resize(size)
    image.paste(Image.composite(right.resize(size), left.resize(size), ramp), (x0, y0))


def paint(image: Image.Image, label: Label) -> None:
    x0, y0, x1, y1 = label.box
    style = label.style
    colors = _row_colors(image, label)
    start = _ink_left(image, label) - int(style.stroke + 1) if style.color == "ink" else x0
    _erase(image, label.box, label.fill)
    body, edge, base = _render(label.text, style, max(label.width, x1 - max(start, x0)), label.base - y0)
    left = x1 - body.width if label.right else x0 + (x1 - x0 - body.width) // 2 if label.center else start
    top = label.base - base
    fill = Image.new("RGB", body.size)
    for y in range(body.height):
        fill.paste(colors[min(max(top + y - y0, 0), len(colors) - 1)], (0, y, body.width, y + 1))
    if style.edge:
        fill = Image.composite(fill, Image.new("RGB", body.size, style.edge), body)
    ink = Image.merge("RGBA", (*fill.split(), edge))
    if style.shadow:
        size = (ink.width + style.shadow + 2, ink.height + style.shadow + 2)
        soft = Image.new("L", size)
        soft.paste(edge, (style.shadow, style.shadow))
        soft = soft.filter(ImageFilter.GaussianBlur(1)).point(lambda value: value * 6 // 10)
        under = Image.merge("RGBA", (*(Image.new("L", size),) * 3, soft))
        under.alpha_composite(ink)
        ink = under
    # Không lấn sang nhãn hàng trên, hàng dưới.
    window = (0, max(0, y0 - top), ink.width, min(ink.height, y1 - top))
    image.alpha_composite(ink.crop(window), (left, top + window[1]))


def draw(number: int, data: bytes) -> bytes:
    """Nhận một file con gốc, trả file đã vẽ nhãn Việt. Kích thước không đổi."""
    width, height, kind = struct.unpack_from("<HHH", data)
    if kind == 3:
        size = width * height * 4
        image = Image.frombytes("RGBA", (width, height), data[16 : 16 + size], "raw", "BGRA")
        for label in LABELS[number]:
            paint(image, label)
        return data[:16] + image.tobytes("raw", "BGRA") + data[16 + size :]
    if kind != 16:
        raise SystemExit(f"File con {number}: kiểu ảnh {kind} chưa hỗ trợ.")
    colors = [tuple(data[16 + 4 * i : 20 + 4 * i]) for i in range(16)]
    start, size = 16 + 64, width * height // 2
    image = Image.new("RGBA", (width, height))
    image.putdata([colors[nibble] for byte in data[start : start + size] for nibble in (byte & 15, byte >> 4)])
    for label in LABELS[number]:
        paint(image, label)
    after = image.tobytes()
    cache = {color: index for index, color in reversed(list(enumerate(colors)))}
    packed = []
    for i in range(0, len(after), 4):
        color = tuple(after[i : i + 4])
        if color not in cache:
            cache[color] = min(range(16), key=lambda index: _distance(colors[index], color))
        packed.append(cache[color])
    pixels = bytes(packed[i] | packed[i + 1] << 4 for i in range(0, len(packed), 2))
    return data[:start] + pixels + data[start + size :]


def _distance(one, two) -> float:
    """So màu đã nhân alpha, để điểm gần trong suốt không bị lẫn màu."""
    return 2 * abs(one[3] - two[3]) + sum(abs(a * one[3] - b * two[3]) / 255 for a, b in zip(one[:3], two[:3]))
