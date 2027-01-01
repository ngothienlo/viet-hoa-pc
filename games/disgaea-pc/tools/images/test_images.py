"""Kiểm tra phần vẽ chữ trong ảnh. Cần font của Windows; phần cần bản cài thì tự bỏ qua.

    .\\.venv\\Scripts\\python.exe games\\disgaea-pc\\tools\\images\\test_images.py
"""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

IMAGES = Path(__file__).resolve().parent
TOOLS = IMAGES.parent
for folder in (TOOLS / "font", TOOLS, IMAGES):
    sys.path.insert(0, str(folder))

import anm_text  # noqa: E402
import black_letters  # noqa: E402
import gametext  # noqa: E402
import nameplates  # noqa: E402
import patch_font  # noqa: E402
import picture  # noqa: E402
import pspfs  # noqa: E402
import title_cards  # noqa: E402
import ui_labels  # noqa: E402
from game_config import ARCHIVE, EXE, FONT_ARCHIVE, install_dir, original  # noqa: E402
from glyphs import charset  # noqa: E402
from PIL import Image  # noqa: E402
from startdat import StartDat, unpack_block  # noqa: E402

HAS_GAME = (install_dir() / EXE).is_file()
HAS_FONTS = not picture.missing_fonts()


@unittest.skipUnless(HAS_FONTS, "thiếu font Windows")
class Letters(unittest.TestCase):
    def test_black_letters_cover_vietnamese(self):
        for name in (picture.BLACK, picture.HAND):
            for char in charset():
                plain = black_letters.letter("a", 40, name).getbbox()
                self.assertIsNotNone(black_letters.letter(char, 40, name).getbbox(), (name, char))
                self.assertIsNotNone(plain)

    def test_breve_tone_is_centred(self):
        # Dấu sắc, huyền của «ă» nằm giữa, ngay trên dấu trăng.
        for char in "ắằ":
            image = black_letters.letter(char, 200)
            body, top = image.getbbox(), black_letters.letter("ă", 200).getbbox()[1]
            mark = image.crop((0, 0, image.width, top - 2)).getbbox()
            self.assertAlmostEqual((mark[0] + mark[2]) / 2, (body[0] + body[2]) / 2, delta=12)

    def test_chancery_has_every_letter(self):
        face = picture.font(picture.CHANCERY, 32)
        blank = bytes(face.getmask("\uffff"))
        for char in charset():
            self.assertNotEqual(bytes(face.getmask(char)), blank, char)


class Data(unittest.TestCase):
    def test_labels_do_not_overlap(self):
        for number, labels in ui_labels.LABELS.items():
            for i, one in enumerate(labels):
                for two in labels[i + 1 :]:
                    a, b = one.box, two.box
                    apart = a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
                    self.assertTrue(apart, (number, one.text, two.text))

    def test_names_exist(self):
        self.assertEqual([n for n in nameplates.NAMES if n not in gametext.NAMEPLATES], [])


@unittest.skipUnless(HAS_GAME and HAS_FONTS, "cần bản cài Disgaea PC và font Windows")
class WithGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = original(ARCHIVE)
        cls.start = StartDat(pspfs.read_file(cls.archive, "START.DAT"))
        fonts = original(FONT_ARCHIVE)
        cls.composer = patch_font.composer(
            *(pspfs.read_file(fonts, name) for name in ("NEW_FONT.FFM", "NEW_FONT_1.TX2", "NEW_FONT_6.TX2"))
        )

    @staticmethod
    def unpack(raw: bytes) -> bytes:
        count = struct.unpack_from("<I", raw)[0]
        edges = [*struct.unpack_from(f"<{count}I", raw, 8), len(raw)]
        return b"".join(unpack_block(raw[edges[i] : edges[i + 1]]) for i in range(count))

    def test_labels(self):
        for number in ui_labels.LABELS:
            old = self.start.file(number)
            new = ui_labels.draw(number, old)
            self.assertEqual(len(new), len(old), number)
            self.assertNotEqual(new, old, number)
            self.assertEqual(new[:16], old[:16], number)

    def test_nameplates(self):
        old = self.start.file(nameplates.FILE)
        new = nameplates.draw(old, self.composer)
        self.assertEqual(len(new), len(old))
        row = nameplates.WIDTH * nameplates.ROW * 4
        # Hàng của Laharl (4) và Vyers (8): chỉ được đổi hàng điểm ảnh ở mép.
        for number in (4, 8):
            start, edge = 16 + (number - 1) * row, nameplates.WIDTH * 4
            self.assertEqual(new[start + edge : start + row - edge], old[start + edge : start + row - edge], number)

    def test_narration(self):
        seen = set()
        for name, unpacked, size, offset in pspfs.read_table(self.archive):
            if not name.startswith("ANM"):
                continue
            raw = pspfs.read_at(self.archive, size, offset)
            new, sheets = anm_text.translate(raw)
            seen.update(sheets)
            if sheets:
                self.assertEqual(len(self.unpack(new)), len(self.unpack(raw)), name)
                # Game cấp bộ nhớ theo cỡ sau giải nén. File nén dài hơn cỡ đó thì game ghi tràn.
                self.assertLess(len(new), unpacked, name)
            else:
                self.assertEqual(new, raw, name)
        self.assertEqual(seen, {sheet.name for sheet in anm_text.SHEETS.values()})

    def test_title_cards(self):
        files = {name: pspfs.read_file(self.archive, name) for name in title_cards.names()}
        for name, data in title_cards.draw(files, self.composer).items():
            self.assertEqual(len(data), len(files[name]), name)
            # Khung viền ngoài vòng tròn giữ nguyên từng byte.
            self.assertEqual(data[16 : 16 + 960], files[name][16 : 16 + 960], name)
            self.assertIsInstance(title_cards.decode(data), Image.Image)


if __name__ == "__main__":
    unittest.main()
