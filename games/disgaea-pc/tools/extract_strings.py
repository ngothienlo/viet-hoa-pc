"""Trích câu tiếng Anh của Disgaea PC vào `locale/vi/strings.csv`.

    .\\.venv\\Scripts\\python.exe games\\disgaea-pc\\tools\\extract_strings.py

Câu đã dịch mà câu gốc không đổi thì giữ nguyên. Chỉ đọc bản cài, không ghi vào đó.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
for folder in (TOOLS / "font", TOOLS):
    sys.path.insert(0, str(folder))

import locale_csv  # noqa: E402
import pspfs  # noqa: E402
from exe_patch import Exe  # noqa: E402
from game_config import ARCHIVE, EXE, original, require_install  # noqa: E402
from startdat import StartDat  # noqa: E402


def main() -> int:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    require_install()
    start = StartDat(pspfs.read_file(original(ARCHIVE), "START.DAT"))
    found = locale_csv.entries(start, Exe(original(EXE).read_bytes()))
    old = {row["id"]: row for row in locale_csv.read_rows()}
    rows = []
    for entry in found:
        row = old.get(entry.key)
        if row is None or row["source"] != entry.source:
            row = {"id": entry.key, "source": entry.source, "vi": "", "status": "todo", "note": ""}
        row["context"] = f"{entry.context} (≤{entry.limit})" if entry.limit else entry.context
        rows.append(row)
    locale_csv.write_rows(rows)
    print(f"Ghi {len(rows)} câu, {sum(1 for row in rows if row['vi'])} câu đã dịch.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
