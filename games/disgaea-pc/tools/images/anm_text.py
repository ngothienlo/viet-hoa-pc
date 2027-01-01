"""Chữ vẽ sẵn trong các file `ANMxx.DAT` của `SUBDATA.DAT`: lời dẫn, tên tập, bài hát Trăng Đỏ.

`ANMxx.DAT` nén như `START.DAT` (xem `startdat.py`). Giải nén ra: số đối tượng, rồi vị trí từng
đối tượng. Mỗi đối tượng có 8 số 16 bit (số thứ 6 là số mảnh), rồi 4 vị trí 32 bit: khung hình,
mảnh, bảng màu, ảnh. Ngay trước khung hình là bảng ảnh, mỗi ảnh 12 byte: vị trí, rộng, cao, số
bit, log2 rộng, log2 cao. Mỗi mảnh 28 byte, 14 số 16 bit có dấu:

    1       số ảnh (byte thấp), số bảng màu (byte cao)
    2, 3    góc trái trên so với tâm          4, 5    chỗ lấy trong ảnh
    6, 7    rộng, cao                         8, 9    tỉ lệ phần trăm
    10, 11  vị trí tâm trên màn hình

Mỗi dòng chữ gốc là một mảnh. Ở đây xóa chữ cũ, xếp các dòng Việt vào chỗ trống của ảnh, rồi sửa
chỗ lấy, kích thước và góc của mảnh. Kích thước file sau giải nén không đổi. Ảnh được nhận ra
bằng mã băm nên bản game khác thì bị bỏ qua, không hỏng.
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass

import black_letters
import picture
from PIL import Image, ImageFilter
from startdat import CHUNK, pack_block, unpack_block

Point = tuple[int, int]
SMALL_CAPS = "small caps"  # Arial đậm bè ngang, chữ đầu từ cao hơn: tên chiến hạm


@dataclass(frozen=True)
class Line:
    """Một dòng Việt. `at` là góc trái trên của các mảnh cũ: mảnh đầu nhận chữ, mảnh sau để trống."""

    text: str
    at: tuple[Point, ...]
    shadow: tuple[Point, ...] = ()  # các mảnh tương ứng trong ảnh bóng
    align: str = ""  # "center", "right", "left" (không rộng hơn mảnh cũ); trống thì theo cả khối


@dataclass(frozen=True)
class Sheet:
    name: str
    font: str
    size: int
    blocks: tuple[tuple[Line, ...], ...]  # các dòng hiện cùng lúc, canh trái với nhau
    keep: tuple[tuple[int, int, int, int], ...] = ()  # vùng trong ảnh giữ nguyên
    gradient: tuple[int, int, int] | None = None  # màu ở chân chữ; đầu chữ màu trắng
    blur: float = 0  # độ nhòe của ảnh bóng
    grow: int = 0  # nét bóng dày thêm
    stretch: float = 1  # bề ngang so với font
    base: int = 14  # hàng của chân chữ trong mảnh gốc


def _line(text: str, *at: Point, shadow: tuple[Point, ...] = (), align: str = "") -> Line:
    return Line(text, at, shadow, align)


def _centered(*rows: tuple[str, Point]) -> tuple[tuple[Line, ...], ...]:
    return tuple((_line(text, at, align="center"),) for text, at in rows)


PROLOGUE = Sheet(
    "Lời dẫn mở đầu",
    picture.CHANCERY,
    19,
    (
        (
            _line("Ma Vương Krichevskoy,", (3, 3), shadow=((1, 1),)),
            _line("chúa tể hùng mạnh của Ma giới...", (126, 3), (2, 27), shadow=((124, 0), (0, 26))),
        ),
        (
            _line("Triều đại lâu dài ấy bỗng khép lại,", (4, 54), shadow=((3, 52),)),
            _line("khi tin ngài băng hà", (29, 76), shadow=((28, 78),)),
            _line("lan khắp vùng đất bóng đêm.", (4, 100), shadow=((4, 106),)),
        ),
        (
            _line("Những ác ma đầy tham vọng", (2, 124), shadow=((1, 132),)),
            _line("lần lượt trỗi dậy,", (4, 148), shadow=((3, 155),)),
            _line("chớp lấy thời cơ,", (4, 172), shadow=((3, 181),)),
        ),
        (
            _line("và thế là mở ra", (1, 206), shadow=((1, 206),)),
            _line("một thời đại loạn lạc.", (2, 230), shadow=((1, 231),)),
        ),
        (_line("Hai năm sau...", (140, 151), shadow=((140, 155),)),),
    ),
    blur=1.2,
    grow=1,
)

CELESTIA = Sheet(
    "Lời dẫn về Thiên giới",
    picture.CHANCERY,
    19,
    (
        (_line("Thiên giới, nơi sinh sống", (5, 3)), _line("của những thiên thần.", (4, 24))),
        (
            _line("Ma giới, Thiên giới", (4, 45)),
            _line("và Nhân giới...", (4, 67)),
            _line("Tương truyền ba thế giới ấy", (3, 88)),
            _line("được nối liền với nhau.", (4, 111)),
        ),
        (
            _line("Đây là một trong những điểm nối", (2, 135)),
            _line("giữa Ma giới và Thiên giới.", (2, 157)),
        ),
        (
            _line("Nhưng nó đã bị phong ấn", (3, 182)),
            _line("sau cánh cổng do các thiên thần", (3, 206)),
            _line("thuở xa xưa dựng nên...", (3, 230)),
        ),
    ),
)

RED_MOON = Sheet(
    "Lời dẫn về Trăng Đỏ",
    picture.CHANCERY,
    19,
    (
        (
            _line("Trăng Đỏ in bóng", (2, 1)),
            _line("trong mắt Laharl,", (2, 22)),
            _line("lay động buồn bã.", (108, 22)),
        ),
        (
            _line("Người mẹ hiền dịu", (1, 43)),
            _line("đã hy sinh mạng mình", (3, 64)),
            _line("để cứu con trai...", (135, 64)),
        ),
        (
            _line("Đứa con chỉ chấp nhận nổi", (3, 84)),
            _line("cái chết của mẹ bằng cách", (6, 105)),
            _line("chối bỏ tình thương...", (6, 126)),
        ),
        (
            _line("Tôi không hình dung nổi", (4, 144)),
            _line("anh ấy đã đau khổ nhường nào.", (4, 165)),
        ),
        (
            _line("Nhưng tôi tin Trăng Đỏ", (4, 189)),
            _line("sẽ gột sạch nỗi buồn ấy.", (4, 210)),
        ),
    ),
)

RED_MOON_END = Sheet(
    "Lời dẫn về Trăng Đỏ, phần cuối",
    picture.CHANCERY,
    19,
    (
        (
            _line("Khi Laharl lần đầu tiên", (6, 1)),
            _line("gọi tôi bằng tên,", (1, 22)),
            _line("tôi nhận ra... Trăng Đỏ", (5, 43)),
            _line("không còn trong mắt anh nữa.", (5, 64)),
        ),
        (
            _line("Tôi sẽ nhớ mãi câu chuyện buồn", (7, 86)),
            _line("về hai mẹ con ấy...", (7, 107)),
        ),
    ),
)

ENDING = Sheet(
    "Lời dẫn kết truyện",
    picture.CHANCERY,
    19,
    (
        (
            _line("Thế là những con người ấy", (4, 8)),
            _line("về dưới trướng vua Laharl.", (6, 29)),
        ),
        (
            _line("Tôi biết mình đã giúp ác ma", (7, 51)),
            _line("kéo con người về phe họ...", (5, 72)),
        ),
        (
            _line("Nhưng dạo này, tôi chẳng còn", (4, 96)),
            _line("bận lòng về chuyện đó nữa.", (4, 117)),
        ),
        (
            _line("Mong một ngày, thiên thần, ác ma", (6, 139)),
            _line("và con người sống vui bên nhau,", (6, 160)),
            _line("như chúng tôi bây giờ.", (3, 181)),
        ),
        (_line("Hết.", (10, 210)),),
    ),
)

WAR = Sheet(
    "Lời dẫn trước chương cuối",
    picture.CHANCERY,
    19,
    (
        (
            _line("Khi biết Thiên giới đứng sau", (4, 0)),
            _line("vụ việc liên quan đến", (6, 21)),
            _line("Lực lượng Phòng vệ Trái Đất,", (14, 42)),
            _line("tôi quyết định về Thiên giới", (4, 63), (4, 84)),
            _line("để hỏi thẳng Đại Thiên Thần.", (4, 105)),
        ),
        (
            _line("Ma giới.", (4, 128)),
            _line("Thiên giới.", (121, 128)),
            _line("Nhân giới.", (4, 149)),
        ),
        (
            _line("Tôi chưa từng nghĩ cuộc chiến này,", (4, 171)),
            _line("cuộc chiến cuốn cả vũ trụ vào,", (4, 192)),
            _line("lại kết thúc bất ngờ như thế...", (4, 213), (4, 234)),
        ),
    ),
)

SILENCE = Sheet(
    "Lời dẫn kết buồn",
    picture.CHANCERY,
    19,
    (
        (
            _line("Sau cùng, tất cả những gì còn lại", (2, 0)),
            _line("là lặng im và trống rỗng.", (2, 18)),
        ),
        (_line("Vài năm sau...", (201, 1), (215, 20), (212, 105)),),
        (_line("Thứ đã mất chẳng thể lấy lại.", (4, 38)),),
        (
            _line("Laharl lặng lẽ hái bông hoa", (2, 58)),
            _line("rồi rời đi, khi màn hạ xuống.", (3, 78)),
        ),
        (_line("Từ đó không ai gặp lại cậu nữa.", (2, 98)),),
    ),
)

TITLES = Sheet(
    "Tên tập",
    picture.SANS,
    15,
    (
        (_line("Tập", (36, 3), align="right"),),
        (_line("Đại chiến Ma giới, phần", (2, 219), align="right"),),
        (_line("Gordon, Người Bảo Vệ Trái Đất", (2, 147), (2, 165), align="center"),),
        *_centered(
            ("Hoàng tử Ma giới", (2, 21)),
            ("Flonne xuất hiện", (1, 39)),
            ("Một chút lòng tốt", (90, 39)),
            ("Món quà của thiên thần", (2, 57)),
            ("Bí mật của Etna", (2, 75)),
            ("Còn tiếp", (120, 75)),
            ("Thử thách của Laharl", (2, 93)),
            ("Thế nào là Ma Vương", (2, 111)),
            ("Chuyển sinh", (2, 129)),
            ("Hết.", (146, 165)),
            ("Thiên thần, ác ma và con người", (2, 183)),
            ("Ý chí anh hùng, đạo Ma Vương", (2, 201)),
        ),
    ),
    keep=((94, 0, 256, 19), (249, 0, 256, 256), (0, 253, 256, 256)),
    base=13,
    stretch=0.88,
)

ETNA_TITLES = Sheet(
    "Tên tập, chế độ Etna",
    picture.SANS,
    15,
    (
        (_line("Tập", (33, 1), align="right"),),
        # Hai mảnh gần trùng nhau, mỗi mảnh dùng cho một tập.
        (_line("Tập cuối", (179, 37), align="right"),),
        (_line("Tập cuối", (180, 37), align="right"),),
        (_line("(tiếp)", (2, 57), align="center"),),
        *_centered(
            ("Etna siêu thứ nguyên", (1, 19)),
            ("Thám Tử Vũ Trụ Etna", (3, 37)),
            ("Biên niên sử Etnarnia", (44, 56)),
            ("Còn tiếp", (3, 74)),
            ("Hết.", (129, 73)),
        ),
    ),
    keep=((95, 0, 256, 18), (249, 0, 256, 256)),
    base=13,
    stretch=0.88,
)

GARGANTUA = Sheet(
    "Chiến hạm Gargantua",
    SMALL_CAPS,
    15,
    ((_line("Chiến Hạm Vũ Trụ", (0, 4), align="center"),),),
    keep=((0, 22, 256, 64), (192, 0, 256, 64)),
    base=13,
)

SONG = Sheet(
    "Bài hát Trăng Đỏ",
    picture.HAND,
    19,
    tuple(
        (_line(text, at, shadow=(at,), align="left"),)
        for text, at in (
            ("Trăng đỏ, trăng đỏ ơi...", (4, 4)),
            ("Gột sạch kẻ mang tội", (4, 36)),
            ("cho họ tái sinh...", (4, 69)),
            ("Sáng ngời giữa trời", (4, 99)),
            ("đêm thâu,", (4, 132)),
            ("chờ đón", (98, 132)),
            ("những linh hồn...", (4, 164)),
            ("Đêm nay ai sẽ", (4, 196)),
            ("được sinh ra?", (4, 227)),
        )
    ),
    gradient=(0xF7, 0xD6, 0xB5),
    blur=1.0,
    grow=2,
    base=19,
)

SHEETS: dict[str, Sheet] = {
    "92be4872f005203882597abc1e79924f": PROLOGUE,
    "2721862e6ab16dd83b695b559f55de8d": CELESTIA,
    "6880a769d87b837d507fbc9c5d23d662": RED_MOON,
    "7e7482ecb7a2328679beb20c6d7478ff": RED_MOON_END,
    "bc73c663103325aabe61106251537f10": ENDING,
    "831a2aa06daf9ba42d996da05a8c5019": WAR,
    "c59fd7f4979196c54654d3de06356509": SILENCE,
    "8933ed123e6c7c9f4bd875ed422ab650": TITLES,
    "518fe5b9740150c162e1f05245fcc55e": ETNA_TITLES,
    "c521a5e892a7f65b1205dae1c2442323": GARGANTUA,
    "b0d154b798879618882d0d9e56527ed1": SONG,
}
PAD = 3  # lề quanh chữ trong ảnh bóng
ZOOM = 4


def _draw(text: str, sheet: Sheet, size: int, limit: int) -> tuple[Image.Image, int]:
    """Vẽ một dòng, phóng to rồi thu lại. Rộng quá `limit` thì ép ngang."""
    if sheet.font == SMALL_CAPS:
        image, base = _small_caps(text, size * ZOOM)
    elif sheet.font == picture.HAND:
        image, base = black_letters.draw(text, size * ZOOM, name=picture.HAND)
    else:
        image, base = picture.draw(text, sheet.font, size * ZOOM)
    above, below = -(-base // ZOOM), -(-(image.height - base) // ZOOM)
    padded = Image.new("L", (image.width, (above + below) * ZOOM))
    padded.paste(image, (0, above * ZOOM - base))
    width = min(limit, max(1, round(image.width / ZOOM * sheet.stretch)))
    small = padded.resize((width, above + below), Image.Resampling.BOX)
    if sheet.font == picture.CHANCERY:  # nét mảnh: thu nhỏ bị nhạt, nên làm đậm lại như chữ gốc
        small = small.point(lambda value: min(255, round(255 * (value / 255) ** 0.52)))
    return small, above


def _small_caps(text: str, size: int) -> tuple[Image.Image, int]:
    canvas, x = Image.new("L", (size * 2 * len(text), 2 * size)), 0
    for i, char in enumerate(text):
        if char == " ":
            x += round(size * 0.4)
            continue
        first = i == 0 or text[i - 1] == " "
        image, base = picture.draw(char.upper(), picture.SANS, size if first else round(size * 0.82), 1.3)
        canvas.paste(image, (x, round(size * 1.4) - base))
        x += image.width + round(size * 0.1)
    box = canvas.getbbox()
    return canvas.crop(box), round(size * 1.4) - box[1]


class Atlas:
    """Một ảnh 4 bit: xóa chữ cũ, xếp và vẽ dòng mới, rồi đổi sang số trong bảng màu."""

    def __init__(self, width: int, height: int, palette: list[tuple[int, int, int, int]], keep, gradient):
        self.width, self.height, self.palette, self.gradient = width, height, palette, gradient
        self.keep = [box for box in keep if box[0] < width and box[1] < height]
        self.taken = list(self.keep)
        self.alpha = Image.new("L", (width, height))
        self.shade = Image.new("L", (width, height))  # 0 ở đầu chữ, 255 ở chân chữ

    def place(self, image: Image.Image) -> Point:
        """Tìm chỗ trống đầu tiên từ trên xuống. Giữa hai dòng chừa một điểm ảnh."""
        w, h = image.width + 1, image.height + 1
        rows = sorted({0, *(box[3] for box in self.taken)})
        columns = sorted({0, *(box[2] for box in self.taken)})
        for y in rows:
            for x in columns:
                if x + image.width > self.width or y + image.height > self.height:
                    continue
                if all(x >= b[2] or x + w <= b[0] or y >= b[3] or y + h <= b[1] for b in self.taken):
                    self.taken.append((x, y, x + w, y + h))
                    self.alpha.paste(image, (x, y))
                    ramp = Image.linear_gradient("L").resize(image.size)
                    self.shade.paste(ramp, (x, y))
                    return x, y
        raise NoRoom

    def encode(self, old: bytes) -> bytes:
        alpha, shade = self.alpha.tobytes(), self.shade.tobytes()
        cache: dict[tuple[int, int], int] = {}
        kept = Image.new("1", (self.width, self.height))
        for box in self.keep:
            kept.paste(1, (box[0], box[1], min(box[2], self.width), min(box[3], self.height)))
        kept_bytes = kept.convert("L").tobytes()
        pixels = bytearray(len(alpha))
        for i, a in enumerate(alpha):
            if kept_bytes[i]:
                pixels[i] = old[i // 2] >> 4 if i & 1 else old[i // 2] & 15
            elif a:
                key = (a, shade[i] if self.gradient else 0)
                if key not in cache:
                    cache[key] = self._nearest(*key)
                pixels[i] = cache[key]
        return bytes(pixels[i] | pixels[i + 1] << 4 for i in range(0, len(pixels), 2))

    def _nearest(self, alpha: int, shade: int) -> int:
        def distance(index: int) -> float:
            *color, a = self.palette[index]
            score = 3.0 * abs(a - alpha)
            if self.gradient and index:
                want = [255 - (255 - end) * shade / 255 for end in self.gradient]
                score += alpha / 255 * sum(abs(have - need) for have, need in zip(color, want))
            return score

        return min(range(16), key=distance)


@dataclass
class Piece:
    """Một mảnh cũ và mọi lần nó xuất hiện. `left`, `top` là chỗ trên màn hình của lần cuối."""

    numbers: list[int]
    left: float
    top: float
    width: float
    scale: float


class AnimObject:
    def __init__(self, data: bytearray, start: int):
        self.data = data
        head = struct.unpack_from("<8H4I", data, start)
        self.count = head[5]
        self.parts, self.palettes, self.pixels = (start + value for value in head[9:12])
        self.start = start
        self.textures = []
        place = start + head[8] - 12
        while place > start + 32:
            offset, width, height, bits, log_w, log_h = struct.unpack_from("<IHHHBB", data, place)
            if not (width == 1 << log_w and height == 1 << log_h and bits in (4, 8) and width >= 16):
                break
            self.textures.insert(0, (start + offset, width, height, bits))
            place -= 12

    def texture(self, number: int) -> bytes:
        offset, width, height, bits = self.textures[number]
        return bytes(self.data[offset : offset + width * height * bits // 8])

    def part(self, number: int) -> tuple[int, ...]:
        return struct.unpack_from("<14h", self.data, self.parts + 28 * number)

    def palette(self, number: int) -> list[tuple[int, int, int, int]]:
        raw = self.data[self.palettes + 64 * number : self.palettes + 64 * number + 64]
        return [tuple(raw[i : i + 4]) for i in range(0, 64, 4)]

    def piece(self, texture: int, at: Point) -> Piece | None:
        found = [n for n in range(self.count) if self._same(self.part(n), texture, at)]
        if not found:
            return None
        part = self.part(found[-1])
        return Piece(
            found,
            part[10] + part[2] * part[8] / 100,
            part[11] + part[3] * part[9] / 100,
            part[6] * part[8] / 100,
            part[8] / 100,
        )

    @staticmethod
    def _same(part: tuple[int, ...], texture: int, at: Point) -> bool:
        return part[1] & 0xFF == texture and (part[4], part[5]) == at and part[6] > 0

    def move(self, piece: Piece, left: float, top: float, at: Point, size: Point) -> None:
        """Trỏ mảnh sang chỗ mới trong ảnh, dời mọi lần xuất hiện đi cùng một khoảng."""
        for number in piece.numbers:
            part = list(self.part(number))
            part[2] += round((left - piece.left) * 100 / part[8])
            part[3] += round((top - piece.top) * 100 / part[9])
            part[4:8] = [*at, *size]
            struct.pack_into("<14h", self.data, self.parts + 28 * number, *part)


def redraw(obj: AnimObject, number: int, sheet: Sheet) -> None:
    """Vẽ lại một ảnh chữ. Chữ không xếp vừa ảnh thì giảm cỡ và làm lại."""
    before = bytes(obj.data)
    for size in range(sheet.size, sheet.size - 5, -1):
        try:
            _redraw(obj, number, sheet, size)
            return
        except NoRoom:
            obj.data[:] = before
    raise SystemExit(f"{sheet.name}: không đủ chỗ xếp chữ trong ảnh.")


class NoRoom(Exception):
    pass


def _redraw(obj: AnimObject, number: int, sheet: Sheet, size: int) -> None:
    """Vẽ lại một ảnh chữ và sửa các mảnh dùng ảnh đó."""
    _offset, width, height, _bits = obj.textures[number]
    atlas = Atlas(width, height, obj.palette(0), sheet.keep, sheet.gradient)
    has_shadow = any(line.shadow for block in sheet.blocks for line in block)
    glow = Atlas(width, height, obj.palette(1), (), None) if has_shadow else None

    jobs = []
    for block in sheet.blocks:
        rows = []
        for line in block:
            pieces = [piece for at in line.at if (piece := obj.piece(number, at))]
            if not pieces:
                continue  # file này không dùng dòng đó, nhưng ảnh vẫn chung một bảng mã băm
            left = min(piece.left for piece in pieces)
            right = max(piece.left + piece.width for piece in pieces)
            scale = pieces[0].scale
            limit = (right - left) / scale - 8 if line.align == "left" else width - 4 - 2 * PAD * bool(glow)
            image, base = _draw(line.text, sheet, size, int(limit))
            rows.append((line, pieces, left, right, scale, image, base))
        if not rows:
            continue
        middle = (min(row[2] for row in rows) + max(row[3] for row in rows)) / 2
        widest = max(row[5].width * row[4] for row in rows)
        for line, pieces, left, right, scale, image, base in rows:
            drawn = image.width * scale
            target = {
                "": middle - widest / 2,
                "left": left,
                "center": (left + right - drawn) / 2,
                "right": right - drawn,
            }[line.align]
            # Tra mảnh bóng trước khi dời mảnh nào, vì chỗ mới có thể trùng chỗ cũ của dòng khác.
            shadows = [piece for at in line.shadow if (piece := obj.piece(number + 1, at))]
            jobs.append((pieces, shadows, target, scale, image, base))

    for pieces, shadows, left, scale, image, base in sorted(jobs, key=lambda job: -job[4].width):
        top = pieces[0].top + (sheet.base - base) * scale
        obj.move(pieces[0], left, top, atlas.place(image), image.size)
        for piece in pieces[1:]:
            obj.move(piece, piece.left, piece.top, (0, 0), (0, 0))
        if shadows:
            soft = Image.new("L", (image.width + 2 * PAD, image.height + 2 * PAD))
            soft.paste(image, (PAD, PAD))
            soft = soft.filter(ImageFilter.MaxFilter(2 * sheet.grow + 1)).filter(ImageFilter.GaussianBlur(sheet.blur))
            obj.move(shadows[0], left - PAD * scale, top - PAD * scale, glow.place(soft), soft.size)
            for piece in shadows[1:]:
                obj.move(piece, piece.left, piece.top, (0, 0), (0, 0))

    for index, sheet_atlas in ((number, atlas), (number + 1, glow)):
        if sheet_atlas is not None:
            old = obj.texture(index)
            start = obj.textures[index][0]
            obj.data[start : start + len(old)] = sheet_atlas.encode(old)


def translate(raw: bytes) -> tuple[bytes, list[str]]:
    """Nhận một file `ANMxx.DAT`, trả file đã vẽ chữ Việt và tên các ảnh đã vẽ."""
    count, chunk = struct.unpack_from("<II", raw)
    if chunk != CHUNK or not 0 < count < 1000:
        return raw, []
    offsets = [*struct.unpack_from(f"<{count}I", raw, 8), len(raw)]
    blocks = [raw[offsets[i] : offsets[i + 1]] for i in range(count)]
    plain = [unpack_block(block) for block in blocks]
    data = bytearray(b"".join(plain))
    done = []
    objects = struct.unpack_from("<I", data)[0]
    if not 0 < objects < 1000:
        return raw, []
    for start in struct.unpack_from(f"<{objects}I", data, 4):
        obj = AnimObject(data, start)
        for number in range(len(obj.textures)):
            sheet = SHEETS.get(hashlib.md5(obj.texture(number)).hexdigest())
            if sheet:
                redraw(obj, number, sheet)
                done.append(sheet.name)
    if not done:
        return raw, []
    place = 0
    for i, old in enumerate(plain):
        new = bytes(data[place : place + len(old)])
        place += len(old)
        if new != old:
            blocks[i] = pack_block(new)
    head = 8 + 4 * count
    offsets = []
    for block in blocks:
        offsets.append(head)
        head += len(block)
    return struct.pack(f"<II{count}I", count, chunk, *offsets) + b"".join(blocks), done
