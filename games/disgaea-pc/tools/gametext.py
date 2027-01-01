"""Chữ nằm ở đâu trong `START.DAT` và cách ghi lại.

- `TALK` (file con 1): hội thoại. Mã lệnh xen với dòng chữ `01 <chữ> 00`. `02` sang trang, `03` hết lời.
  Dài ngắn tùy ý: bảng vị trí được tính lại.
- `SCRIPT` (file con 0): chữ trong cảnh, lệnh `32 <độ dài> <chữ> 00`. Không dài hơn bản gốc được.
- `TABLES`: bảng dữ liệu, mỗi ô chữ có độ dài cố định.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

import textcodec

TALK = 1
SCRIPT = 0
CHARACTERS = 44
CHARACTER_SIZE = 216
WIDE = rb"(?:[\x81-\x9f\xe0-\xfc][\x40-\xfc])"
LATIN = re.compile(rb"\x82[\x60-\x9a]")
LINE = re.compile(rb"\x01(" + WIDE + rb"+)\x00")
SCRIPT_LINE = re.compile(rb"\x32(.)(" + WIDE + rb"{2,})\x00", re.S)

# Số ở lệnh 08 là hàng trong texture tên nhân vật (file con 26), cộng 1.
NAMEPLATES = {
    0: "", 1: "????", 2: "Noble Demon", 4: "Laharl", 5: "Etna", 6: "Prinny Squad", 7: "Sassy Demon",
    8: "Vyers", 9: "Mid-Boss", 10: "Big Sis Prinny", 11: "Cute Angel", 12: "Seraph Lamington", 13: "Flonne",
    14: "Stern Angel", 15: "Vulcanus", 16: "Zombie", 18: "Greedy Demon", 19: "Hoggmeiser", 20: "Kid Demon",
    21: "Hoggmeiser's Son", 22: "Noble Demon", 23: "Laharl's Father", 24: "Imp", 25: "Sexy Demon",
    26: "Etna & Flonne", 27: "Fearless Demon", 28: "Maderas", 34: "Overlord", 36: "Aramis", 37: "Wicked Demon",
    38: "Handsome Man", 39: "Jennifer", 40: "Gordon", 41: "Robot", 42: "Thursday", 43: "General Carter",
    44: "Sharp-Eyed Man", 45: "Kurtis", 48: "Astronaut", 49: "EDF Soldier", 53: "Prinny?", 55: "Flonne the Fallen",
    56: "Gordon & Jennifer", 57: "Fake Laharl", 58: "Young Etna", 59: "Scorlia", 60: "Justice Flonne",
    61: "Dark Flonne", 62: "Dark Durian", 63: "Antoire", 64: "Porkmeister",
}  # fmt: skip


@dataclass(frozen=True)
class Column:
    name: str
    offset: int
    limit: int  # số chữ tối đa


@dataclass(frozen=True)
class Table:
    name: str
    file: int
    record: int
    columns: tuple[Column, ...]


TABLES = (
    Table("SKILL", 41, 172, (Column("name", 8, 16), Column("desc", 41, 56))),
    Table("JOB", 42, 64, (Column("name", 0, 16),)),
    Table("CHAR", CHARACTERS, CHARACTER_SIZE, (Column("name", 0, 16), Column("title", 33, 13))),
    Table("CHARHELP", 47, 116, (Column("desc", 2, 56),)),
    Table("ITEM", 48, 184, (Column("name", 0, 16), Column("desc", 33, 57))),
    Table("MAP", 49, 40, (Column("name", 0, 17),)),
    Table("GEO", 50, 148, (Column("name", 0, 16), Column("desc", 33, 56))),
    Table("ASSEMBLY", 55, 164, (Column("name", 6, 22), Column("desc", 51, 56))),
    Table("WISH", 57, 36, (Column("name", 0, 14),)),
    Table("CLASS", 58, 736, (Column("name", 0, 16), *(Column(f"line{i + 1}", 33 + 87 * i, 43) for i in range(8)))),
    Table("MUSIC", 59, 148, (Column("name", 8, 10), Column("desc", 29, 56))),
    Table("GEOCUBE", 60, 152, (Column("name", 2, 16), Column("desc", 35, 56))),
)


def _wide_at(data: bytes, pos: int) -> bytes:
    match = re.compile(WIDE + rb"*").match(data, pos)
    return match.group() if match else b""


def table_cells(table: Table, data: bytes):
    """Lần lượt (id, số hàng, cột, byte chữ gốc)."""
    for row in range(struct.unpack_from("<I", data)[0]):
        start = 8 + row * table.record
        for column in table.columns:
            raw = _wide_at(data, start + column.offset)
            if LATIN.search(raw):
                yield f"{table.name}/{row:03}/{column.name}", row, column, raw


def write_cell(data: bytearray, table: Table, row: int, column: Column, old: bytes, text: str) -> None:
    raw = textcodec.encode(text)
    if len(raw) > 2 * column.limit:
        raise textcodec.EncodeError(f"dài {len(raw) // 2} chữ, tối đa {column.limit}")
    start = 8 + row * table.record + column.offset
    size = max(len(raw), len(old))
    data[start : start + size] = raw.ljust(size, b"\0")


@dataclass
class Page:
    """Các dòng của một trang hội thoại, hoặc một lựa chọn."""

    key: str
    speaker: str
    choice: bool
    lines: list[tuple[int, int, bytes]] = field(default_factory=list)  # (đầu, cuối, chữ) trong record

    @property
    def source(self) -> str:
        return "\n".join(textcodec.decode(raw) for _start, _end, raw in self.lines)


def character_names(data: bytes) -> dict[int, str]:
    names = {}
    for row in range(struct.unpack_from("<I", data)[0]):
        start = 8 + row * CHARACTER_SIZE
        names[struct.unpack_from("<H", data, start + 86)[0]] = textcodec.decode(_wide_at(data, start))
    return names


class Talk:
    def __init__(self, data: bytes, names: dict[int, str]):
        self.count = struct.unpack_from("<I", data)[0]
        self.head = data[:8]
        self.records = [bytearray(data[8 + 32 * i : 40 + 32 * i]) for i in range(self.count)]
        base = 8 + 32 * self.count
        offsets = [*(struct.unpack_from("<I", record)[0] for record in self.records), len(data) - base]
        self.bodies = [data[base + offsets[i] : base + offsets[i + 1]] for i in range(self.count)]
        self.names = names

    def event(self, number: int) -> int:
        return struct.unpack_from("<I", self.records[number], 4)[0]

    def pages(self, number: int) -> list[Page]:
        body = self.bodies[number]
        pages: list[Page] = []
        current: Page | None = None
        speaker = ""
        end = 0
        for match in LINE.finditer(body):
            gap = body[end : match.start()]
            speaker = self._speaker(gap, speaker)
            # Byte 14 cuối có khi là một nửa số hiệu giọng nói của lệnh 06.
            choice = gap.endswith(b"\x14") and gap[-3:-2] != b"\x06"
            if current is None or choice or current.choice or b"\x02" in _commands(gap) or b"\x03" in _commands(gap):
                current = Page(f"TALK/{number:04}/{len(pages) + 1:02}", speaker, choice)
                pages.append(current)
            current.lines.append((match.start(), match.end(), match.group(1)))
            end = match.end()
        return pages

    def _speaker(self, gap: bytes, previous: str) -> str:
        plate = re.search(rb"\x08(.\x00)[\x00-\x04]", gap, re.S)
        if plate:
            number = struct.unpack("<H", plate.group(1))[0]
            if number in NAMEPLATES:
                return NAMEPLATES[number]
        person = re.search(rb"\x07\x01\x00\x05(..)", gap, re.S)
        if person:
            number = struct.unpack("<H", person.group(1))[0]
            return "" if number == 0xFFFF else self.names.get(number, f"#{number}")
        return "" if b"\x07" in gap and b"\x08\xff\xff" in gap else previous

    def rewrite(self, number: int, texts: dict[str, list[str]]) -> None:
        """Thay dòng chữ của các trang. Trang mới có thể nhiều hoặc ít dòng hơn."""
        body = self.bodies[number]
        out = bytearray()
        position = 0
        for page in self.pages(number):
            lines = texts.get(page.key)
            if lines is None:
                continue
            for order, (start, end, _raw) in enumerate(page.lines):
                out += body[position:start]
                part = lines if len(page.lines) == 1 else lines[order : order + 1]
                if order == len(page.lines) - 1:
                    part = lines[order:]
                for line in part:
                    out += b"\x01" + textcodec.encode(line) + b"\0"
                position = end
        out += body[position:]
        self.bodies[number] = bytes(out)

    def save(self) -> bytes:
        offset = 0
        head = bytearray(self.head)
        for record, body in zip(self.records, self.bodies):
            struct.pack_into("<I", record, 0, offset)
            head += record
            offset += len(body)
        return bytes(head) + b"".join(self.bodies)


def _commands(gap: bytes) -> bytes:
    """Bỏ tham số của các lệnh hay gặp, để 02 và 03 còn lại đúng là lệnh."""
    return re.sub(rb"[\x04\x05\x06\x08\x09\x0a\x0b\x0c\x0e\x18]..", b"", gap[:3], flags=re.S) + gap[3:]


def script_lines(data: bytes):
    """Lần lượt (vị trí chữ, số byte dành cho chữ kể cả số 0 cuối, byte chữ)."""
    for match in SCRIPT_LINE.finditer(data):
        size = match.group(1)[0]
        raw = match.group(2)
        if size == len(raw) + 1 and LATIN.search(raw):
            yield match.start(2), size, raw
