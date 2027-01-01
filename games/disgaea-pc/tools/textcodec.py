"""Đổi chữ giữa game (Shift-JIS chữ rộng) và bản dịch.

Game lưu `Ｌａｈａｒｌ`; CSV lưu `Laharl`. Chữ ASCII một byte trong game chỉ gặp ở mã định dạng
(`%d`, `%s`), xuống dòng, và nút bấm (`{L1}`, `{R1}` trong CSV). `％＜＞` giữ dạng chữ rộng trong CSV, để
không bị nhầm với mã định dạng và thẻ. Chữ Việt không có trong
Shift-JIS nên mượn mã của chữ Kanji hiếm, xem `DONORS`.
"""

from __future__ import annotations

import re
import unicodedata

from glyphs import charset

# 134 chữ Kanji ở trang 6 của NEW_FONT, không có trong bản tiếng Anh. Thứ tự khớp `glyphs.charset()`.
DONORS = (
    "鮹鮻鯀鯆鯊鯏鯑鯒鯔鯡鯢鯣鯤鯰鯱鯲鯵鰄鰆鰈鰉鰊鰌鰒鰓鰔鰕鰛鰡鰤鰥鰮鰰鰲鰾鱆鱇鱠鱧鱶鱸鳧鳫鳬鳰鴃鴆鴇鴈鴉鴒鴕鴟鴣鴦鴪鴬鴾"
    "鴿鵁鵄鵆鵈鵐鵑鵙鵞鵠鵤鵲鵺鶇鶉鶏鶚鶤鶩鶫鶯鶲鶸鶺鶻鷁鷂鷄鷆鷏鷓鷙鷦鷭鷯鷸鷽鸙鸚鸛鸞鹵鹸鹹鹽麁麈麋麌麑麒麕麝麥麩麪麭麸麺麼麾黌黍黎黏黐黔黜黝點黠黥黨黯鼇鼈"
)
VIETNAMESE = charset()
TO_DONOR = dict(zip(VIETNAMESE, DONORS))
FROM_DONOR = {donor: char for char, donor in TO_DONOR.items()}

FORMAT = re.compile(r"%[0-9.]*[sdf]|\{[LR]1\}|\n")
QUOTES = {"'": "’", '"': "”", "‘": "’", "–": "-", "…": "..."}


class EncodeError(ValueError):
    pass


def decode(raw: bytes) -> str:
    """Byte của game sang chữ trong CSV."""
    text = []
    pos = 0
    wide = any(byte > 0x7F for byte in raw)
    while pos < len(raw):
        byte = raw[pos]
        if (0x81 <= byte <= 0x9F or 0xE0 <= byte <= 0xFC) and pos + 1 < len(raw):
            char = raw[pos : pos + 2].decode("cp932")
            code = ord(char)
            if char == "\u3000":
                char = " "
            elif 0xFF01 <= code <= 0xFF5E and char not in "％＜＞":
                char = chr(code - 0xFEE0)
            text.append(FROM_DONOR.get(char, char))
            pos += 2
        elif wide and raw[pos : pos + 2] in (b"L1", b"R1"):
            text.append("{" + raw[pos : pos + 2].decode() + "}")
            pos += 2
        else:
            text.append(chr(byte))
            pos += 1
    return "".join(text)


def encode(text: str, ascii_only: bool = False) -> bytes:
    """Chữ trong CSV sang byte của game. `ascii_only`: chuỗi gốc là ASCII, giữ chữ không dấu một byte."""
    text = unicodedata.normalize("NFC", text)
    out = bytearray()
    pos = 0
    while pos < len(text):
        match = FORMAT.match(text, pos)
        if match:
            out += match.group().strip("{}").encode("ascii")
            pos = match.end()
            continue
        char = text[pos]
        pos += 1
        if ascii_only and " " <= char <= "~":
            out.append(ord(char))
            continue
        for part in QUOTES.get(char, char):
            if part in TO_DONOR:
                part = TO_DONOR[part]
            elif part == " ":
                part = "\u3000"
            elif "!" <= part <= "~":
                part = chr(ord(part) + 0xFEE0)
            try:
                code = part.encode("cp932")
            except UnicodeEncodeError:
                raise EncodeError(f"game không có chữ {part!r}") from None
            if len(code) != 2:
                raise EncodeError(f"chữ một byte {part!r}")
            out += code
    return bytes(out)
