"""Danh sách mọi câu của game, và đọc `locale/vi/strings.csv`."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import gametext
import textcodec
from exe_patch import Exe
from startdat import StartDat

CSV_PATH = Path(__file__).resolve().parents[1] / "locale" / "vi" / "strings.csv"
FIELDS = ["id", "context", "source", "vi", "status", "note"]
CLASS_LINES = 8


@dataclass(frozen=True)
class Entry:
    key: str
    context: str
    source: str
    limit: int  # số chữ tối đa, 0 là không giới hạn


def entries(start: StartDat, exe: Exe) -> list[Entry]:
    found: list[Entry] = []
    for place, raw in exe.strings():
        found.append(Entry(f"EXE/{place:06X}", "EXE", textcodec.decode(raw), 0))
    for table in gametext.TABLES:
        data = start.file(table.file)
        story: dict[int, list[str]] = {}
        for key, row, column, raw in gametext.table_cells(table, data):
            text = textcodec.decode(raw)
            if column.name.startswith("line"):
                story.setdefault(row, []).append(text)
            else:
                found.append(Entry(key, table.name, text, column.limit))
        found += [Entry(f"{table.name}/{row:03}/text", table.name, " ".join(lines), 0) for row, lines in story.items()]
    for place, size, raw in gametext.script_lines(start.file(gametext.SCRIPT)):
        found.append(Entry(f"SCRIPT/{place:06X}", "SCRIPT", textcodec.decode(raw), (size - 1) // 2))
    talk = gametext.Talk(start.file(gametext.TALK), gametext.character_names(start.file(gametext.CHARACTERS)))
    for number in range(talk.count):
        for page in talk.pages(number):
            context = "TALK (lựa chọn)" if page.choice else "TALK"
            found.append(Entry(page.key, f"{context}: {page.speaker}" if page.speaker else context, page.source, 0))
    return found


def read_rows(path: Path = CSV_PATH) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(rows: list[dict[str, str]], path: Path = CSV_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
