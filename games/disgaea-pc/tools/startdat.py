"""Đọc, ghi `START.DAT`: file lớn cắt thành khối 128 KB, mỗi khối nén kiểu `IMY`.

Header: số khối, cỡ khối (131072), rồi vị trí từng khối. Ghép các khối lại được một file gồm
98 file con: số file con, rồi vị trí từng file con.

Nén `IMY`: dữ liệu là từ 16 bit. Một luồng mã điều khiển và một luồng từ nguyên văn.
- mã < 0x10: chép mã+1 từ nguyên văn
- mã 0x10–0xBF: lặp lại một từ nguyên văn đã dùng, lùi (mã-0x10)+1 từ
- mã ≥ 0xC0: chép (mã & 15)+1 từ đã giải nén, cách 2, W, W+2 hoặc W-2 byte (W = 128)
Cờ bit 0 ở byte 10 nghĩa là khối để nguyên, không nén.
"""

from __future__ import annotations

import bisect
import struct

import numpy as np

CHUNK = 0x20000
WIDTH = 128


def unpack_block(block: bytes) -> bytes:
    if block[:4] != b"IMY\0":
        raise SystemExit("Khối dữ liệu không phải IMY.")
    width, flags, _bits, height, palette = struct.unpack_from("<HBBHH", block, 8)
    pos = 32 + 4 * palette
    size = width * height
    if flags & 1:
        return bytes(block[pos : pos + size])
    length = struct.unpack_from("<H", block, pos)[0]
    pos += 2
    if length == 0:
        length = struct.unpack_from("<I", block, pos)[0]
        pos += 4
    literal = pos + length
    back = (2, width, width + 2, width - 2)
    out = bytearray()
    while len(out) < size:
        code = block[pos]
        pos += 1
        if code < 0x10:
            count = 2 * code + 2
            out += block[literal : literal + count]
            literal += count
        elif code < 0xC0:
            at = literal - 2 * (code - 0x10) - 2
            out += block[at : at + 2]
        else:
            count = 2 * (code & 15) + 2
            distance = back[(code - 0xC0) >> 4]
            start = len(out) - distance
            if distance >= count:
                out += out[start : start + count]
            else:
                for step in range(0, count, 2):
                    out += out[start + step : start + step + 2]
    return bytes(out[:size])


def pack_block(data: bytes) -> bytes:
    """Nén một khối. Chiều cao là số hàng 128 byte.

    Cờ bit 0 cho phép để nguyên khối, nhưng bản gốc không có khối nào như vậy, và file con ghi
    nguyên sẽ dài hơn cỡ sau giải nén trong bảng của archive. Vì vậy khối nào sửa cũng nén lại.
    """
    data = data.ljust(-(-len(data) // WIDTH) * WIDTH, b"\0")
    words = np.frombuffer(data, "<u2")
    count = len(words)
    # Với mỗi cách lùi: từ vị trí i, bao nhiêu từ liền giống phần đã giải nén.
    runs = []
    for distance in (2, WIDTH, WIDTH + 2, WIDTH - 2):
        step = distance // 2
        same = np.zeros(count, bool)
        same[step:] = words[step:] == words[:-step]
        stops = np.append(np.nonzero(~same)[0], count)
        runs.append((stops[np.searchsorted(stops, np.arange(count))] - np.arange(count)).clip(0, 16))
    best = np.maximum.reduce(runs)
    which = np.argmax(np.stack(runs), axis=0)
    length, choice = best.tolist(), which.tolist()
    control, literal = bytearray(), bytearray()
    place = 0
    while place < count:
        if length[place]:
            control.append(0xC0 | choice[place] << 4 | length[place] - 1)
            place += length[place]
            continue
        end = place + 1
        while end < count and end - place < 16 and not length[end]:
            end += 1
        control.append(end - place - 1)
        literal += data[2 * place : 2 * end]
        place = end
    size = struct.pack("<H", len(control)) if len(control) < 0x10000 else struct.pack("<HI", 0, len(control))
    head = b"IMY\0" + struct.pack("<IHBBHH", len(data) + 32, WIDTH, 0x10, 0x08, len(data) // WIDTH, 0)
    return head.ljust(32, b"\0") + size + control + literal


class StartDat:
    def __init__(self, raw: bytes):
        count, chunk = struct.unpack_from("<II", raw)
        if chunk != CHUNK or not 0 < count < 10000:
            raise SystemExit("START.DAT không đúng cấu trúc đã biết.")
        offsets = [*struct.unpack_from(f"<{count}I", raw, 8), len(raw)]
        self.blocks = [raw[offsets[i] : offsets[i + 1]] for i in range(count)]
        self.cache: dict[int, bytes] = {}
        tail = struct.unpack_from("<HBBH", self.blocks[-1], 8)
        self.size = CHUNK * (count - 1) + tail[0] * tail[3]
        files = struct.unpack("<I", self.read(0, 4))[0]
        self.files = list(struct.unpack(f"<{files}I", self.read(4, 4 * files)))
        # File con đã dời xuống cuối thì vị trí không còn tăng dần.
        edges = sorted([*self.files, self.size])
        self.sizes = [edges[bisect.bisect_right(edges, start)] - start for start in self.files]

    def block(self, number: int) -> bytes:
        if number not in self.cache:
            self.cache[number] = unpack_block(self.blocks[number])
        return self.cache[number]

    def read(self, offset: int, size: int) -> bytes:
        first, last = offset // CHUNK, (offset + size - 1) // CHUNK
        data = b"".join(self.block(i) for i in range(first, last + 1))
        return data[offset - first * CHUNK : offset - first * CHUNK + size]

    def file(self, number: int) -> bytes:
        return self.read(self.files[number], self.sizes[number])

    def _write(self, offset: int, data: bytes) -> None:
        while data:
            number, start = divmod(offset, CHUNK)
            part = data[: CHUNK - start]
            block = bytearray(self.block(number))
            block[start : start + len(part)] = part
            self.cache[number] = bytes(block)
            self.blocks[number] = pack_block(self.cache[number])
            offset += len(part)
            data = data[len(part) :]

    def replace(self, number: int, data: bytes) -> None:
        """Thay một file con. Dài hơn chỗ cũ thì đặt ở cuối, file con khác không dời chỗ."""
        room = self.sizes[number]
        if len(data) <= room:
            self._write(self.files[number], data.ljust(room, b"\0"))
            return
        offset = -(-self.size // 16) * 16
        end = -(-(offset + len(data)) // WIDTH) * WIDTH
        last = self.block(len(self.blocks) - 1)
        while (len(self.blocks) - 1) * CHUNK + len(last) < end:
            base = (len(self.blocks) - 1) * CHUNK
            grown = last.ljust(min(CHUNK, end - base), b"\0")
            number_last = len(self.blocks) - 1
            self.cache[number_last], self.blocks[number_last] = grown, pack_block(grown)
            if base + len(grown) >= end:
                break
            self.blocks.append(b"")
            last = self.cache[len(self.blocks) - 1] = b""
        self._write(offset, data)
        self._write(4 + 4 * number, struct.pack("<I", offset))
        self.files[number], self.sizes[number], self.size = offset, len(data), end

    def save(self) -> bytes:
        position = 8 + 4 * len(self.blocks)
        offsets = []
        for block in self.blocks:
            offsets.append(position)
            position += len(block)
        return struct.pack(f"<II{len(offsets)}I", len(offsets), CHUNK, *offsets) + b"".join(self.blocks)
