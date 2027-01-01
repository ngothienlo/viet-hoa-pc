"""Tạo bản vá Disgaea PC từ bản cài của người chơi. Launcher gọi `build()`.

Ghi hai file: `SUBDATA.DAT` (câu Việt trong `START.DAT`, ảnh có chữ vẽ lại, thêm trang font đã
vẽ chữ Việt) và `dis1_st.exe` (bề rộng chữ Việt, chuỗi giao diện). `DATA.DAT` chỉ đọc, không sửa. Đọc file gốc
qua bản sao lưu của launcher. Repo và bản exe của launcher không chứa file nào của game.

    python games/disgaea-pc/tools/build_patch.py "<thư mục cài>" "<thư mục ra>"
"""

from __future__ import annotations

import io
import os
import shutil
import sys
from pathlib import Path
from typing import Callable

TOOLS = Path(__file__).resolve().parent
FONT_TOOLS = TOOLS / "font"
IMAGE_TOOLS = TOOLS / "images"
# Module của game này. Game khác có module trùng tên, nên bỏ cache trước và sau khi build.
MODULES = (
    "game_config", "extract_strings", "locale_csv", "pspfs", "startdat", "gametext", "textcodec", "layout",
    "exe_patch", "glyphs", "patch_font", "picture", "black_letters", "game_letters", "anm_text", "title_cards",
    "nameplates", "ui_labels",
)  # fmt: skip
FONT_NAME = "NEW_FONT_VI.TX2"


def _use_own_modules() -> None:
    for folder in (IMAGE_TOOLS, FONT_TOOLS, TOOLS):
        while str(folder) in sys.path:
            sys.path.remove(str(folder))
        sys.path.insert(0, str(folder))
    for name in MODULES:
        sys.modules.pop(name, None)


def build(install: Path, out: Path, log: Callable[[str], None] | None = None) -> None:
    """Ghi bản vá vào `out` (xóa sạch trước). Lỗi thì ném SystemExit kèm thông báo tiếng Việt."""
    if log is None:
        real = sys.stdout

        def log(line: str) -> None:
            if real is not None:
                real.write(line + "\n")
                real.flush()

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    saved = {key: os.environ.get(key) for key in ("VH_INSTALL_DIR", "VH_PATCH_DIR")}
    os.environ["VH_INSTALL_DIR"] = str(install)
    os.environ["VH_PATCH_DIR"] = str(out)
    try:
        _use_own_modules()
        import locale_csv

        texts = {row["id"]: row["vi"] for row in locale_csv.read_rows() if row["vi"].strip()}
        log(f"Có {len(texts)} câu tiếng Việt.")
        write(texts, out, log)
    finally:
        for key, old in saved.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old
        for name in MODULES:
            sys.modules.pop(name, None)


def write(texts: dict[str, str], out: Path, log: Callable[[str], None]) -> None:
    import patch_font
    import pspfs
    import textcodec
    from exe_patch import Exe
    from game_config import ARCHIVE, EXE, FONT_ARCHIVE, original
    from startdat import StartDat

    source = original(ARCHIVE)
    exe = Exe(original(EXE).read_bytes())
    start = StartDat(pspfs.read_file(source, "START.DAT"))
    problems = translate(start, texts)

    log("Vẽ chữ Việt vào font...")
    fonts = original(FONT_ARCHIVE)
    font_files = [pspfs.read_file(fonts, name) for name in ("NEW_FONT.FFM", "NEW_FONT_1.TX2", "NEW_FONT_6.TX2")]
    page6, glyphs = patch_font.build(*font_files, textcodec.DONORS)
    replaced = draw_images(source, start, patch_font.composer(*font_files), log)
    log(f"Ghi {ARCHIVE}...")
    count = len(pspfs.read_index(source))
    replaced["START.DAT"] = (start.save(), start.size)
    pspfs.rewrite(source, out / ARCHIVE, replaced, {FONT_NAME: page6})

    strings = {}
    for place, raw in exe.strings():
        text = texts.get(f"EXE/{place:06X}")
        if text:
            try:
                strings[place] = (raw, textcodec.encode(text, all(byte < 0x80 for byte in raw)))
            except textcodec.EncodeError as error:
                problems.append(f"EXE/{place:06X}: {error}")
    (out / EXE).write_bytes(exe.patch(strings, glyphs, count))
    log(f"{EXE}: {len(strings)} chuỗi.")
    for line in problems[:20]:
        log(f"Bỏ qua {line}")
    if problems:
        log(f"{len(problems)} câu không ghi được, giữ tiếng Anh.")
    verify(out / ARCHIVE, out / EXE, count)


def draw_images(source: Path, start, composer, log: Callable[[str], None]) -> dict[str, tuple[bytes, int]]:
    """Vẽ lại các ảnh có chữ tiếng Anh. Trả tên file trong archive -> (nội dung, cỡ sau giải nén)."""
    import nameplates
    import picture
    import pspfs

    log("Vẽ bảng tên người nói...")
    start.replace(nameplates.FILE, nameplates.draw(start.file(nameplates.FILE), composer))
    missing = picture.missing_fonts()
    if missing:
        log(f"Windows thiếu font {', '.join(missing)}. Giữ tiếng Anh ở các ảnh khác.")
        return {}

    import anm_text
    import title_cards
    import ui_labels

    log("Vẽ nhãn giao diện...")
    for number in ui_labels.LABELS:
        start.replace(number, ui_labels.draw(number, start.file(number)))
    replaced: dict[str, tuple[bytes, int]] = {}
    log("Vẽ lời dẫn và tên tập...")
    for name, unpacked, size, offset in pspfs.read_table(source):
        if name.startswith("ANM"):
            raw = pspfs.read_at(source, size, offset)
            drawn, sheets = anm_text.translate(raw)
            if sheets:
                replaced[name] = (drawn, unpacked)
    log("Vẽ ảnh tiêu đề tập...")
    cards = title_cards.draw({name: pspfs.read_file(source, name) for name in title_cards.names()}, composer)
    replaced.update({name: (data, 0) for name, data in cards.items()})
    return replaced


def translate(start, texts: dict[str, str]) -> list[str]:
    """Ghi câu Việt vào các file con. Trả danh sách câu không ghi được."""
    import gametext
    import layout
    import textcodec

    problems: list[str] = []
    for table in gametext.TABLES:
        original = start.file(table.file)
        data = bytearray(original)
        story: dict[int, list] = {}
        for key, row, column, raw in gametext.table_cells(table, original):
            if column.name.startswith("line"):
                story.setdefault(row, []).append((column, raw))
                continue
            text = texts.get(key)
            if text:
                try:
                    gametext.write_cell(data, table, row, column, raw, text)
                except textcodec.EncodeError as error:
                    problems.append(f"{key}: {error}")
        for row, cells in story.items():
            text = texts.get(f"{table.name}/{row:03}/text")
            if not text:
                continue
            columns = [column for column in table.columns if column.name.startswith("line")]
            lines = layout.wrap(text, layout.CLASS_WIDTH, 43)
            if len(lines) > len(columns):
                problems.append(f"{table.name}/{row:03}/text: {len(lines)} dòng, tối đa {len(columns)}")
                continue
            old = {column.name: raw for column, raw in cells}
            for column, line in zip(columns, lines + [""] * (len(columns) - len(lines))):
                gametext.write_cell(data, table, row, column, old.get(column.name, b""), line)
        if data != original:
            start.replace(table.file, bytes(data))

    original = start.file(gametext.SCRIPT)
    data = bytearray(original)
    for place, size, _raw in gametext.script_lines(original):
        text = texts.get(f"SCRIPT/{place:06X}")
        if not text:
            continue
        try:
            raw = textcodec.encode(text)
            if len(raw) >= size:
                raise textcodec.EncodeError(f"dài {len(raw) // 2} chữ, tối đa {(size - 1) // 2}")
            data[place : place + size] = raw.ljust(size, b"\0")
        except textcodec.EncodeError as error:
            problems.append(f"SCRIPT/{place:06X}: {error}")
    if data != original:
        start.replace(gametext.SCRIPT, bytes(data))

    # Tên nhân vật chỉ dùng cho cột ngữ cảnh, không cần ở đây.
    talk = gametext.Talk(start.file(gametext.TALK), {})
    changed = False
    for number in range(talk.count):
        lines = {}
        for page in talk.pages(number):
            text = texts.get(page.key)
            if not text:
                continue
            wrapped = [text] if page.choice else layout.wrap(text, layout.TALK_WIDTH)
            if len(wrapped) > max(layout.TALK_LINES, len(page.lines)):
                problems.append(f"{page.key}: {len(wrapped)} dòng, tối đa {layout.TALK_LINES}")
                continue
            try:
                for line in wrapped:
                    textcodec.encode(line)
            except textcodec.EncodeError as error:
                problems.append(f"{page.key}: {error}")
                continue
            lines[page.key] = wrapped
        if lines:
            talk.rewrite(number, lines)
            changed = True
    if changed:
        start.replace(gametext.TALK, talk.save())
    return problems


def verify(archive: Path, exe: Path, count: int) -> None:
    """Đọc lại file vừa ghi."""
    import gametext
    import pspfs
    from startdat import StartDat

    index = pspfs.read_index(archive)
    if len(index) != count + 1 or index[-1][0] != FONT_NAME:
        raise SystemExit("SUBDATA.DAT vừa tạo thiếu trang font.")
    start = StartDat(pspfs.read_file(archive, "START.DAT"))
    talk = gametext.Talk(start.file(gametext.TALK), {})
    if talk.count != 1520 or len(start.files) != 98:
        raise SystemExit("START.DAT vừa tạo đọc lại không đúng.")
    if exe.read_bytes()[:2] != b"MZ":
        raise SystemExit("Exe vừa tạo không đúng.")


def main() -> int:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    build(Path(sys.argv[1]), Path(sys.argv[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
