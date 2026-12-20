"""Reconstruct the historical input only in temporary directories used by mutation tests."""
import csv
import shutil
from pathlib import Path

REFERENCE_WEEK = "2026-12-07"
REFERENCE_INDEX = 309


def copy_reference_input(source: Path, target: Path) -> None:
    if source.resolve() == target.resolve():
        raise ValueError("Historical fixtures must be separate from production inputs")
    if source.name == "tab_licensing_open_questions_ledger.csv":
        source = source.parents[2] / "content/legal_reviews/snapshots/2026-11-29.csv"
    if source.name not in {"VN_DARU_Weekly_Index.csv", "VN_DARU_10Papers_Panel.csv", "VN_DARU_Article_Manifest_Public.csv"}:
        shutil.copy2(source, target)
        return
    with source.open(encoding="utf-8-sig", newline="") as src, target.open("w", encoding="utf-8", newline="") as dst:
        reader = csv.reader(src)
        header = next(reader)
        col = header.index("week")
        writer = csv.writer(dst, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(row for row in reader if row[col] <= REFERENCE_WEEK)
