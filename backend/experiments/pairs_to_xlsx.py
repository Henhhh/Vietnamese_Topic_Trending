"""Makes a readable Excel sheet of the pairs to label (the CSV is hard to read in Excel).

    python -m backend.experiments.pairs_to_xlsx                 # pairs_to_label.csv -> pairs_to_label.xlsx
    python -m backend.experiments.pairs_to_xlsx --read          # print how many pairs are labelled

The sheet has the label and note right after the pair number, the two titles and descriptions side by side
with wrapped text, and the dates and links at the far right. `label` has a drop-down: 1, 0 or u.
Label in the .xlsx. The CSV is no longer kept in the repository: make_label_pairs writes it again (same seed).
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

DIR = Path("docs/labels")
CSV = DIR / "pairs_to_label.csv"
XLSX = DIR / "pairs_to_label.xlsx"

# (header, source column in the CSV, width in characters, wrap text)
COLUMNS = [
    ("pair_id", "pair_id", 7, False),
    ("label", "label", 8, False),
    ("note", "note", 22, True),
    ("A_source", "A_source", 11, False),
    ("A_title", "A_title", 40, True),
    ("A_description", "A_description", 55, True),
    ("B_source", "B_source", 11, False),
    ("B_title", "B_title", 40, True),
    ("B_description", "B_description", 55, True),
    ("A_published_at", "A_published_at", 22, False),
    ("B_published_at", "B_published_at", 22, False),
    ("A_url", "A_url", 30, False),
    ("B_url", "B_url", 30, False),
]


def build() -> None:
    """Make the Excel sheet from the pairs CSV."""
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        write_sheet(list(csv.DictReader(f)), XLSX)


def write_sheet(rows: list[dict], path: Path) -> None:
    """Write the rows as a readable sheet (label drop-down, wrapped text); refuses to overwrite."""
    if path.exists():
        raise SystemExit(f"{path} exists: delete it first if you really want to start the labelling over.")
    wb = Workbook()
    ws = wb.active
    ws.title = "pairs_to_label"
    ws.append([h for h, *_ in COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="305496")
        cell.alignment = Alignment(vertical="center")

    band = PatternFill("solid", fgColor="EAF1FB")
    for n, row in enumerate(rows, start=2):
        ws.append([int(row[src]) if src == "pair_id" else row[src] for _, src, _, _ in COLUMNS])
        lines = 1
        for col, (_, src, width, wrap) in enumerate(COLUMNS, start=1):
            cell = ws.cell(n, col)
            cell.alignment = Alignment(vertical="top", wrap_text=wrap, horizontal="center" if col <= 2 else None)
            if wrap:
                lines = max(lines, math.ceil(len(row[src]) * 1.1 / width))
            if n % 2 == 0:
                cell.fill = band
        ws.row_dimensions[n].height = min(409, max(30, 15 * lines))

    for col, (_, _, width, _) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[ws.cell(1, col).column_letter].width = width
    ws.freeze_panes = "C2"  # header, pair_id and label stay in view
    check = DataValidation(type="list", formula1='"1,0,u"', allow_blank=True, showErrorMessage=True,
                           errorTitle="Label", error="Use 1 (same event), 0 (different event) or u (cannot tell).")
    ws.add_data_validation(check)
    check.add(f"B2:B{len(rows) + 1}")
    ws.sheet_view.zoomScale = 100
    wb.save(path)
    print(f"{len(rows)} pairs -> {path}")


def progress() -> None:
    """Print how many pairs are labelled 1, 0 or u."""
    ws = load_workbook(XLSX, read_only=True).active
    labels = [str(r[1]).strip() if r[1] is not None else "" for r in ws.iter_rows(min_row=2, values_only=True)]
    print(f"{sum(1 for x in labels if x)} of {len(labels)} labelled:",
          {k: labels.count(k) for k in ("1", "0", "u")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--read", action="store_true")
    progress() if ap.parse_args().read else build()
