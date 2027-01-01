"""Kiểm tra công cụ của Disgaea PC. Phần cần bản cài thì tự bỏ qua khi máy không có game.

    .\\.venv\\Scripts\\python.exe games\\disgaea-pc\\tools\\test_disgaea.py
"""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
for folder in (TOOLS / "font", TOOLS):
    sys.path.insert(0, str(folder))

import apply_fixes  # noqa: E402
import gametext  # noqa: E402
import layout  # noqa: E402
import pspfs  # noqa: E402
import startdat  # noqa: E402
import textcodec  # noqa: E402
from exe_patch import Exe  # noqa: E402
from game_config import ARCHIVE, EXE, install_dir, original  # noqa: E402

HAS_GAME = (install_dir() / EXE).is_file()


class Codec(unittest.TestCase):
    def test_donors(self):
        self.assertEqual(len(textcodec.VIETNAMESE), 134)
        self.assertEqual(len(set(textcodec.DONORS)), 134)
        for donor in textcodec.DONORS:
            self.assertEqual(donor.encode("cp932").decode("cp932"), donor)

    def test_round_trip(self):
        text = "Ế, ngươi là Ma Vương à? %d HL, bấm △ hoặc {L1}"
        self.assertEqual(textcodec.decode(textcodec.encode(text)), text)
        self.assertEqual(textcodec.encode("%d", False), b"%d")

    def test_unknown_char(self):
        with self.assertRaises(textcodec.EncodeError):
            textcodec.encode("€")


class Layout(unittest.TestCase):
    def test_wrap(self):
        text = "Dậy đi, Điện hạ! Tiên vương băng hà đã hai năm rồi mà ngài vẫn còn ngủ say như chết thế kia à?"
        lines = layout.wrap(text, layout.TALK_WIDTH)
        self.assertEqual(" ".join(lines), text)
        self.assertLessEqual(len(lines), 3)
        self.assertTrue(all(layout.width(line) <= layout.TALK_WIDTH for line in lines))

    def test_glued_words(self):
        text = "Tin nóng đây. Cha của Điện hạ, Ma Vương Krichevskoy, băng hà rồi, thật đấy chứ không đùa đâu."
        lines = layout.wrap(text, layout.TALK_WIDTH)
        self.assertTrue(any("Ma Vương" in line for line in lines))
        self.assertEqual(" ".join(lines), text)

    def test_keeps_break(self):
        self.assertEqual(layout.wrap("a\nb", 900), ["a", "b"])

    def test_accent_has_base_width(self):
        self.assertEqual(layout.width("ế"), layout.width("e"))


class Blocks(unittest.TestCase):
    def test_store(self):
        data = bytes(range(256)) * 512
        self.assertEqual(startdat.unpack_block(startdat.store_block(data)), data)


class Talk(unittest.TestCase):
    def build(self, body: bytes) -> gametext.Talk:
        return gametext.Talk(struct.pack("<II", 1, 1) + struct.pack("<II", 0, 7) + bytes(24) + body, {})

    def line(self, text: str) -> bytes:
        return b"\x01" + textcodec.encode(text) + b"\0"

    def test_rewrite_changes_line_count(self):
        talk = self.build(
            b"\x07\x01\x01\x08\x04\x00\x01" + self.line("Hello there") + self.line("old man") + b"\x02"
            + self.line("Bye") + b"\x03\xff"
        )
        first, second = talk.pages(0)
        self.assertEqual((first.speaker, first.source), ("Laharl", "Hello there\nold man"))
        talk.rewrite(0, {first.key: ["Chào"], second.key: ["Tạm", "biệt"]})
        self.assertEqual([page.source for page in talk.pages(0)], ["Chào", "Tạm\nbiệt"])
        self.assertTrue(talk.bodies[0].endswith(b"\x03\xff"))


class Checks(unittest.TestCase):
    def test_limits(self):
        row = {"id": "ITEM/000/name", "context": "ITEM (≤16)", "source": "Sword"}
        self.assertEqual(apply_fixes.problems(row, "Kiếm"), [])
        self.assertTrue(apply_fixes.problems(row, "Kiếm dài quá mười sáu"))

    def test_format_order(self):
        row = {"id": "EXE/0", "context": "EXE", "source": "%s has %d"}
        self.assertTrue(apply_fixes.problems(row, "%d của %s"))


@unittest.skipUnless(HAS_GAME, "máy không có Disgaea PC")
class Installed(unittest.TestCase):
    def test_archive_round_trip(self):
        source = original(ARCHIVE)
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / ARCHIVE
            pspfs.rewrite(source, target, {}, {})
            self.assertEqual(target.read_bytes(), source.read_bytes())

    def test_start_replace(self):
        start = startdat.StartDat(pspfs.read_file(original(ARCHIVE), "START.DAT"))
        before = [start.file(number) for number in (0, 2, 41, 97)]
        longer = start.file(1) + b"x" * 200_000
        start.replace(1, longer)
        again = startdat.StartDat(start.save())
        self.assertEqual(again.file(1)[: len(longer)], longer)
        self.assertEqual(before, [again.file(number)[: len(data)] for number, data in zip((0, 2, 41, 97), before)])

    def test_exe_strings(self):
        exe = Exe(original(EXE).read_bytes())
        texts = {place: textcodec.decode(raw) for place, raw in exe.strings()}
        self.assertIn("Continue", texts.values())
        self.assertGreater(len(texts), 800)


if __name__ == "__main__":
    unittest.main()
