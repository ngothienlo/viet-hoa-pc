"""Đọc, ghi archive `PSPFS_V1` (`DATA.DAT`, `SUBDATA.DAT`).

Header 16 byte: `PSPFS_V1`, số file, 0. Sau đó mỗi file một mục 52 byte: tên (40),
kích thước sau giải nén (0 nếu file không nén), kích thước, vị trí.
Dữ liệu từng file căn theo 512 byte. Sau mỗi file luôn có ít nhất một byte đệm: file dài tròn 512
byte thì đệm thêm cả 512 byte.
"""

from __future__ import annotations

import struct
from pathlib import Path

MAGIC = b"PSPFS_V1"
ENTRY = 52
ALIGN = 512


def read_index(path: Path) -> list[tuple[str, int, int]]:
    """Trả (tên, kích thước, vị trí) theo đúng thứ tự trong archive."""
    return [(name, size, offset) for name, _unpacked, size, offset in read_table(path)]


def read_table(path: Path) -> list[tuple[str, int, int, int]]:
    """Trả (tên, kích thước sau giải nén, kích thước, vị trí)."""
    with path.open("rb") as handle:
        head = handle.read(16)
        if head[:8] != MAGIC:
            raise SystemExit(f"{path.name} không phải archive PSPFS_V1.")
        count = struct.unpack_from("<I", head, 8)[0]
        table = handle.read(ENTRY * count)
    return [
        (table[pos : pos + 40].split(b"\0")[0].decode("ascii"), *struct.unpack_from("<III", table, pos + 40))
        for pos in range(0, ENTRY * count, ENTRY)
    ]


def read_file(path: Path, name: str) -> bytes:
    for entry, size, offset in read_index(path):
        if entry == name:
            return read_at(path, size, offset)
    raise SystemExit(f"Không thấy {name} trong {path.name}.")


def read_at(path: Path, size: int, offset: int) -> bytes:
    with path.open("rb") as handle:
        handle.seek(offset)
        return handle.read(size)


def rewrite(
    source: Path, target: Path, replace: dict[str, tuple[bytes, int]], append: dict[str, bytes]
) -> None:
    """Chép archive, thay vài file và thêm file mới ở cuối bảng. Số thứ tự file cũ không đổi.

    `replace`: tên -> (nội dung, kích thước sau giải nén).
    """
    index = read_table(source)
    names = [entry[0] for entry in index]
    missing = [name for name in replace if name not in names]
    if missing:
        raise SystemExit(f"{source.name} không có {', '.join(missing)}.")
    layout = [(name, *replace.get(name, (None, unpacked)), size, offset) for name, unpacked, size, offset in index]
    layout += [(name, data, 0, len(data), 0) for name, data in append.items()]

    placed: list[tuple[str, int, int, int]] = [("", 0, 0, 0)] * len(layout)
    with source.open("rb") as src, target.open("wb") as out:
        position = 16 + ENTRY * len(layout)
        # Ghi theo thứ tự vị trí gốc; file thêm mới nằm cuối.
        order = sorted(range(len(layout)), key=lambda i: (i >= len(index), layout[i][4], i))
        for i in order:
            name, data, unpacked, size, offset = layout[i]
            if data is None:
                src.seek(offset)
                data = src.read(size)
            position = (position // ALIGN + 1) * ALIGN
            out.seek(position)
            out.write(data)
            placed[i] = (name, unpacked, len(data), position)
            position += len(data)
        out.write(b"\0" * (ALIGN - position % ALIGN))
        out.seek(0)
        out.write(MAGIC + struct.pack("<II", len(layout), 0))
        for name, unpacked, size, offset in placed:
            out.write(name.encode("ascii").ljust(40, b"\0") + struct.pack("<III", unpacked, size, offset))
