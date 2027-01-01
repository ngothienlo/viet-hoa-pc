"""Gộp bản dịch vào `locale/vi/strings.csv` của Disgaea PC, có kiểm trước khi ghi.

Mỗi file là TSV UTF-8, một câu một dòng: `id<TAB>câu Việt`. Xuống dòng trong câu viết là `\\n`.
Câu bị loại nếu lệch `%d`, `%s`, `{L1}`, có chữ game không vẽ được, hoặc dài quá chỗ chứa.
Câu có cùng ngữ cảnh và cùng câu gốc mà chưa dịch thì nhận cùng bản dịch (`--same`).

    python games/disgaea-pc/tools/apply_fixes.py --dry-run lo1.tsv
    python games/disgaea-pc/tools/apply_fixes.py --same lo1.tsv lo2.tsv
"""

from __future__ import annotations

import argparse
import io
import re
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
for folder in (TOOLS / "font", TOOLS):
    sys.path.insert(0, str(folder))

import layout  # noqa: E402
import locale_csv  # noqa: E402
import textcodec  # noqa: E402

TOKEN = re.compile(r"%[0-9.]*[sdf]|\{[LR]1\}")
CLASS_WIDTH = 920


def problems(row: dict[str, str], vi: str) -> list[str]:
    source, context = row["source"], row["context"]
    found = []
    if not vi.strip():
        return ["câu Việt trống"]
    # Thứ tự của %s, %d phải giữ nguyên: game điền theo thứ tự.
    if TOKEN.findall(source) != TOKEN.findall(vi):
        found.append(f"mã định dạng lệch: {TOKEN.findall(source)} và {TOKEN.findall(vi)}")
    try:
        textcodec.encode(vi)
    except textcodec.EncodeError as error:
        found.append(str(error))
    limit = re.search(r"≤(\d+)", context)
    if limit and len(vi) > int(limit.group(1)):
        found.append(f"dài {len(vi)} chữ, tối đa {limit.group(1)}")
    if context.startswith("TALK") and "lựa chọn" not in context:
        lines = layout.wrap(vi, layout.TALK_WIDTH)
        most = max(layout.TALK_LINES, source.count("\n") + 1)
        if len(lines) > most:
            found.append(f"{len(lines)} dòng, tối đa {most}")
    if row["id"].startswith("CLASS/") and row["id"].endswith("/text"):
        lines = layout.wrap(vi, CLASS_WIDTH, 43)
        if len(lines) > locale_csv.CLASS_LINES:
            found.append(f"{len(lines)} dòng, tối đa {locale_csv.CLASS_LINES}")
    if row["id"].startswith("EXE/") and source.count("\n") != vi.count("\n"):
        found.append("số dòng lệch")
    return found


def read_tsv(path: Path) -> list[tuple[str, str]]:
    pairs = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            key, _tab, vi = line.partition("\t")
            pairs.append((key.strip(), vi.replace("\\n", "\n")))
    return pairs


def main() -> int:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="chỉ kiểm tra, không ghi CSV")
    parser.add_argument("--same", action="store_true", help="điền luôn câu trùng chưa dịch")
    args = parser.parse_args()

    rows = locale_csv.read_rows()
    by_id = {row["id"]: row for row in rows}
    accepted = rejected = 0
    for path in args.files:
        for key, vi in read_tsv(path):
            row = by_id.get(key)
            issues = ["không có id trong CSV"] if row is None else problems(row, vi)
            if issues:
                rejected += 1
                print(f"loại {key}: {'; '.join(issues)}")
                continue
            row["vi"], row["status"] = vi, "review"
            row["note"] = "giữ nguyên" if vi == row["source"] else ""
            accepted += 1
    filled = 0
    if args.same:
        known = {(row["context"], row["source"]): row for row in rows if row["vi"]}
        for row in rows:
            twin = known.get((row["context"], row["source"]))
            if not row["vi"] and twin is not None:
                row["vi"], row["status"], row["note"] = twin["vi"], twin["status"], twin["note"]
                filled += 1
    print(f"Nhận {accepted}, loại {rejected}, điền câu trùng {filled}.")
    if not args.dry_run:
        locale_csv.write_rows(rows)
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main())
