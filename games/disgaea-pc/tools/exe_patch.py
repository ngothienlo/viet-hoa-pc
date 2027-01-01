"""Vá `dis1_st.exe`: bề rộng chữ Việt, trang font mới, chuỗi giao diện.

Hàm vẽ chữ ở 0x50C4D0 đổi Shift-JIS sang UTF-8 rồi tra ô trong `NEW_FONT`. Chữ ASCII có bảng bề
rộng riêng, chữ khác luôn rộng 22/40. Ba chỗ rẽ dưới đây làm chữ Việt dùng bề rộng và luật dãn
chữ của chữ ASCII gốc, và dời chữ nặng xuống đúng chân dòng:

- 0x50C94C: sau khi có mã UTF-8, tra bảng chữ Việt. Có thì coi như chữ ASCII gốc.
- 0x50CF1B: cộng độ dời dọc.
- 0x50C0E0: trả bề rộng của chữ gốc, cộng thêm phần móc của ơ, ư.
- 0x4F3800: hàm đo bề rộng theo mã Shift-JIS, dùng để tính khung menu và canh giữa. Đổi mã mượn
  thành mã của chữ gốc trước khi đo.

Mã mới, bảng và chuỗi dài hơn chỗ cũ nằm trong section `.vh` thêm ở cuối exe.
Game chỉ vá được đúng bản exe có `SHA256`.
"""

from __future__ import annotations

import hashlib
import re
import struct

import textcodec

SHA256 = "61328136fe2b947df7e69711d3eb337ea3a03ca888cf4875a96f5231a64297d1"
BASE = 0x400000
SECTION = b".vh\0\0\0\0\0"

# Chuỗi của bản tiếng Anh. Khối 0x1447F0–0x149700 là của bản tiếng Nhật, không dịch.
STRING_RANGES = ((0x135C9C, 0x135FE0), (0x14A1A0, 0x151838))
SKIP = re.compile(
    r"^(WW+|X+|XXX|AF .*|OBJ .*|ALL S|KM2.*|NO\s.*|[RSXYZ]?[XYZ]%d|F (INC|DEC|SPD.*)|STOP .*|NEXT|OFZ.*|HDD|UMD|ISO|MS|"
    r"MAP%.*|GEO%.*|%[0-9]*ddm|EDIT|SE|N[Oo]%.*|.*\\n.*Warning.*)$"
)

FONT_IDS = 0x555E48  # bảng: ID trong mã -> số thứ tự trong archive
FONT_PAGE6 = 0x2500
VOICE_TEXT = re.compile(rb"(?:[\x81-\x9f\xe0-\xfc][\x40-\xfc]|[\x20-\x7e\n])+")


class Exe:
    def __init__(self, data: bytes, check: bool = True):
        digest = hashlib.sha256(data).hexdigest()
        if check and digest != SHA256:
            raise SystemExit("dis1_st.exe không phải phiên bản mà bản dịch hỗ trợ. Chưa vá gì.")
        self.data = bytearray(data)
        self.pe = struct.unpack_from("<I", data, 0x3C)[0]
        count, optional = struct.unpack_from("<H", data, self.pe + 6)[0], struct.unpack_from("<H", data, self.pe + 20)[0]
        self.table = self.pe + 24 + optional
        self.sections = [struct.unpack_from("<8sIIII", data, self.table + 40 * i) for i in range(count)]
        self.pointers = self._relocations()

    def offset(self, address: int) -> int:
        rva = address - BASE
        for _name, _size, start, raw_size, raw in self.sections:
            if start <= rva < start + raw_size:
                return raw + rva - start
        raise ValueError(hex(address))

    def address(self, offset: int) -> int:
        for _name, _size, start, raw_size, raw in self.sections:
            if raw <= offset < raw + raw_size:
                return BASE + start + offset - raw
        raise ValueError(hex(offset))

    def _relocations(self) -> dict[int, list[int]]:
        """Địa chỉ được trỏ tới -> các vị trí trong file chứa con trỏ đó, theo bảng .reloc."""
        section = next(item for item in self.sections if item[0].startswith(b".reloc"))
        pos, end = section[4], section[4] + section[1]
        found: dict[int, list[int]] = {}
        while pos < end:
            page, size = struct.unpack_from("<II", self.data, pos)
            if size == 0:
                break
            for entry in struct.unpack_from(f"<{(size - 8) // 2}H", self.data, pos + 8):
                if entry >> 12 == 3:
                    at = self.offset(BASE + page + (entry & 0xFFF))
                    found.setdefault(struct.unpack_from("<I", self.data, at)[0], []).append(at)
            pos += size
        return found

    def strings(self):
        """Lần lượt (vị trí, byte gốc) của các chuỗi tiếng Anh có mã trỏ tới."""
        for start, end in STRING_RANGES:
            for match in VOICE_TEXT.finditer(self.data, start, end):
                raw = bytes(match.group())
                if self.data[match.end()] != 0 or self.address(match.start()) not in self.pointers:
                    continue
                text = textcodec.decode(raw)
                if re.search(r"[A-Za-z]{2}", re.sub(r"%[0-9.]*[sdf]", "", text)) and not SKIP.match(text):
                    yield match.start(), raw

    def patch(self, texts: dict[int, tuple[bytes, bytes]], glyphs, font_index: int) -> bytes:
        """`texts`: vị trí -> (byte gốc, byte mới). `glyphs`: (chữ mượn, chữ gốc, dời dọc, cộng bề rộng)."""
        last = self.sections[-1]
        rva = -(-(last[2] + last[1]) // 0x1000) * 0x1000
        block = bytearray()
        entries = len(glyphs)
        code, yoff, width, letter = (BASE + rva + 4 * i for i in range(4))
        table = BASE + rva + 16
        block += bytes(16)
        for donor, base, offset, extra in glyphs:
            upper = base.isupper()
            utf8 = int.from_bytes(donor.encode("utf-8"), "big") << 8
            block += struct.pack("<IBbbB", utf8, ord(base), offset, extra, 0 if upper else 1)
        widths = BASE + rva + len(block)
        for donor, base, _offset, _extra in glyphs:
            wide = chr(ord(base) + 0xFEE0)
            block += struct.pack("<HH", *(int.from_bytes(char.encode("cp932"), "big") for char in (donor, wide)))
        block += bytes(-len(block) % 16)
        start = BASE + rva + len(block)
        machine = _Code(start)

        # Tra chữ Việt. ecx = mã UTF-8 dời trái 8 bit.
        lookup = machine.here()
        machine.raw("33C0")  # xor eax, eax
        loop = machine.here()
        machine.raw("3B0CC5", table)  # cmp ecx, [eax*8+table]
        machine.short("74", "found")
        machine.raw("40")  # inc eax
        machine.raw("3D", entries)  # cmp eax, entries
        machine.short("72", loop)
        machine.short("EB", "out")
        machine.label("found")
        machine.raw("890D", code)  # mov [code], ecx
        machine.raw("0FBE14C5", table + 5)  # movsx edx, byte [eax*8+table+5]
        machine.raw("8915", yoff)
        machine.raw("0FBE14C5", table + 6)
        machine.raw("8915", width)
        machine.raw("0FB614C5", table + 4)  # movzx edx, byte [eax*8+table+4]
        machine.raw("8915", letter)
        machine.raw("837D2401")  # cmp dword [ebp+24h], 1
        machine.short("74", "proportional")
        machine.raw("C705", letter, 0)  # chữ rộng cố định: không dùng bề rộng chữ gốc
        machine.raw("8B542458")  # mov edx, [esp+58h]
        machine.short("EB", "out")
        machine.label("proportional")
        machine.raw("89542458")  # mov [esp+58h], edx
        machine.raw("C744241401000000")  # mov dword [esp+14h], 1
        machine.raw("0FB604C5", table + 7)
        machine.raw("A3", 0x6E80F4)
        machine.label("out")
        machine.raw("81F9008094E2")  # lệnh bị thay: cmp ecx, 0E2948000h
        machine.jump(0x50C952)
        self._hook(0x50C94C, bytes.fromhex("81F9008094E2"), lookup)

        vertical = machine.here()
        machine.raw("B8FEFFFFFF")  # mov eax, -2
        machine.raw("3B0D", code)  # cmp ecx, [code]
        machine.short("75", "flat")
        machine.raw("0305", yoff)  # add eax, [yoff]
        machine.label("flat")
        machine.jump(0x50CF20)
        self._hook(0x50CF1B, bytes.fromhex("B8FEFFFFFF"), vertical)

        advance = machine.here()
        machine.raw("3B0D", code)
        machine.short("75", "other")
        machine.raw("833D", letter, suffix="00")  # cmp dword [letter], 0
        machine.short("74", "other")
        machine.raw("8B0D", letter)  # mov ecx, [letter]
        machine.call(0x50BD60)
        machine.raw("0305", width)
        machine.raw("C3")
        machine.label("other")
        machine.raw("8D81000000E0")  # lệnh bị thay: lea eax, [ecx-20000000h]
        machine.jump(0x50C0E6)
        self._hook(0x50C0E0, bytes.fromhex("8D81000000E0"), advance)

        measure = machine.here()
        machine.raw("33C0")  # xor eax, eax
        again = machine.here()
        machine.raw("0FB71485", widths)  # movzx edx, word [eax*4+widths]
        machine.raw("3BD1")  # cmp edx, ecx
        machine.short("74", "borrowed")
        machine.raw("40")
        machine.raw("3D", entries)
        machine.short("72", again)
        machine.short("EB", "measured")
        machine.label("borrowed")
        machine.raw("0FB70C85", widths + 2)  # movzx ecx, word [eax*4+widths+2]
        machine.label("measured")
        machine.raw("8D81C07EFFFF")  # lệnh bị thay: lea eax, [ecx-8140h]
        machine.jump(0x4F3806)
        self._hook(0x4F3800, bytes.fromhex("8D81C07EFFFF"), measure)
        block += machine.finish()

        # Trang font 6 đọc từ SUBDATA.DAT (archive số 1).
        struct.pack_into("<I", self.data, self.offset(FONT_IDS + 4 * FONT_PAGE6), 0x1000000 | font_index)

        for place, (old, new) in texts.items():
            if self.data[place : place + len(old) + 1] != old + b"\0":
                raise SystemExit(f"Chuỗi ở {place:#x} không khớp bản gốc.")
            room = len(old)
            while self.data[place + room] == 0 and (place + room + 1) % 4:
                room += 1
            if len(new) <= room:
                self.data[place : place + room] = new.ljust(room, b"\0")
                continue
            target = BASE + rva + len(block)
            block += new + b"\0"
            block += bytes(-len(block) % 4)
            for pointer in self.pointers[self.address(place)]:
                struct.pack_into("<I", self.data, pointer, target)
        return self._add_section(rva, bytes(block))

    def _hook(self, address: int, old: bytes, target: int) -> None:
        at = self.offset(address)
        if self.data[at : at + len(old)] != old:
            raise SystemExit(f"Mã ở {address:#x} không khớp bản gốc.")
        jump = b"\xe9" + struct.pack("<i", target - address - 5)
        self.data[at : at + len(old)] = jump.ljust(len(old), b"\x90")

    def _add_section(self, rva: int, block: bytes) -> bytes:
        size = -(-len(block) // 512) * 512
        raw = -(-len(self.data) // 512) * 512
        count = len(self.sections)
        entry = self.table + 40 * count
        if any(self.data[entry : entry + 40]):
            raise SystemExit("Exe không còn chỗ cho section mới.")
        self.data[entry : entry + 40] = struct.pack(
            "<8sIIIIIIHHI", SECTION, len(block), rva, size, raw, 0, 0, 0, 0, 0xE0000060
        )
        struct.pack_into("<H", self.data, self.pe + 6, count + 1)
        optional = self.pe + 24
        struct.pack_into("<I", self.data, optional + 56, -(-(rva + len(block)) // 0x1000) * 0x1000)
        # Mã mới dùng địa chỉ tuyệt đối, nên tắt ASLR của exe này.
        flags = struct.unpack_from("<H", self.data, optional + 70)[0]
        struct.pack_into("<H", self.data, optional + 70, flags & ~0x40)
        return bytes(self.data.ljust(raw, b"\0")) + block.ljust(size, b"\0")


class _Code:
    """Ghép mã máy x86 với nhãn nhảy ngắn."""

    def __init__(self, start: int):
        self.start = start
        self.bytes = bytearray()
        self.labels: dict[str, int] = {}
        self.fixes: list[tuple[int, str]] = []

    def here(self) -> int:
        return self.start + len(self.bytes)

    def label(self, name: str) -> None:
        self.labels[name] = self.here()

    def raw(self, opcode: str, *values: int, suffix: str = "") -> None:
        self.bytes += bytes.fromhex(opcode) + b"".join(struct.pack("<I", v) for v in values) + bytes.fromhex(suffix)

    def short(self, opcode: str, target: str | int) -> None:
        self.bytes += bytes.fromhex(opcode) + b"\0"
        if isinstance(target, int):
            self.bytes[-1] = (target - self.here()) & 0xFF
        else:
            self.fixes.append((len(self.bytes) - 1, target))

    def jump(self, target: int) -> None:
        self.bytes += b"\xe9" + struct.pack("<i", target - self.here() - 5)

    def call(self, target: int) -> None:
        self.bytes += b"\xe8" + struct.pack("<i", target - self.here() - 5)

    def finish(self) -> bytes:
        for at, name in self.fixes:
            distance = self.labels[name] - (self.start + at + 1)
            if not -128 <= distance <= 127:
                raise ValueError(name)
            self.bytes[at] = distance & 0xFF
        return bytes(self.bytes)
