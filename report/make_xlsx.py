"""
report/make_xlsx.py
Part 2 Results Step 4c: the submission spreadsheet.
Student: 23135689

    "Extract a simple table from your database, consisting of the following
     columns
       - repository_id
       - project_type
       - project_title
       - primary_class
       - secondary_class // if any
       - no_project_files // No files in project in total
     Submit the table as an XLSX spreadsheet on moo.uni1.de"

The column list is taken literally and in the professor's order. Nothing extra
is added to the submission sheet, so it stays exactly the table that was asked
for; the supporting detail lives in the PDF report and the database instead.

`no_project_files` is the total number of files in the project (all files, not
just the classified ones), per the professor's inline comment "No files in
project in total".
"""

import os

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT_XLSX = os.path.join(ROOT, "23135689-sq26-classification.xlsx")

COLUMNS = [
    ("repository_id", 14),
    ("project_type", 16),
    ("project_title", 78),
    ("primary_class", 52),
    ("secondary_class", 52),
    ("no_project_files", 17),
]

QUERY = """
    SELECT p.repository_id,
           p.type,
           p.title,
           pc.primary_class_name,
           pc.secondary_class_name,
           (SELECT COUNT(*) FROM FILES f WHERE f.project_id = p.id)
    FROM PROJECTS p
    LEFT JOIN PROJECT_CLASSIFICATION pc ON pc.project_id = p.id
    ORDER BY p.repository_id, p.id
"""


def build_xlsx(conn, out_path=OUT_XLSX):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "classification"

    header_fill = PatternFill("solid", fgColor="1F3864")
    header_font = Font(bold=True, color="FFFFFF")

    for i, (name, width) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=i, value=name)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = width

    rows = conn.execute(QUERY).fetchall()
    for r, row in enumerate(rows, start=2):
        for c, value in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=value)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{len(rows) + 1}"

    wb.save(out_path)
    print(f"[XLSX] {len(rows)} rows -> {os.path.basename(out_path)}")
    return out_path
