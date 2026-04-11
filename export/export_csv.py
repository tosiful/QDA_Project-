"""
export/export_csv.py
Export every DB table to a CSV file in the export_csv/ folder.
Student: 23135689
"""

import csv
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from db.database import get_db_path

TABLES     = ["REPOSITORIES", "PROJECTS", "FILES", "KEYWORDS", "PERSON_ROLE", "LICENSES"]
EXPORT_DIR = os.path.join(os.path.dirname(__file__), "..", "export_csv")


def export_all():
    os.makedirs(EXPORT_DIR, exist_ok=True)
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row

    for table in TABLES:
        rows = conn.execute(f"SELECT * FROM {table}").fetchall()
        if not rows:
            print(f"[EXPORT] {table}: empty – skipped.")
            continue
        out_path = os.path.join(EXPORT_DIR, f"{table.lower()}.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows([dict(r) for r in rows])
        print(f"[EXPORT] {table}: {len(rows)} rows  →  {out_path}")

    conn.close()
    print("[EXPORT] Done.")


if __name__ == "__main__":
    export_all()
