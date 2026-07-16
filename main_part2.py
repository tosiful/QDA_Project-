"""
main_part2.py - QDArchive Seeding, Part 2: Classification
Student: 23135689

Runs the whole Part 2 pipeline end to end:

    Step 1  merge the seeding database(s) into one, remove duplicates,
            derive PROJECT_TYPE for every project
    Step 2  build the ISIC Rev. 5 classifier (lexicon + base-data extraction)
    Step 3  run it per project and per primary data file, by project type
            and by repository
    Step 4  emit the deliverables: the classification DB, the XLSX table
            and the PDF report

Usage:
    python main_part2.py                 # full pipeline
    python main_part2.py --no-files      # metadata only (fast, skips PDF text)
    python main_part2.py --limit 50      # first 50 projects (smoke test)
    python main_part2.py --reports-only  # regenerate XLSX + PDF from the DB
    python main_part2.py --stats         # print the Step 4b summary and exit
"""

import argparse
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from classification.merge import merge, OUT_DB
from classification.project_type import assign_types, PROJECT_TYPES
from classification.run_classification import run, summary_by_repository


def open_db(path=OUT_DB):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def print_summary(conn):
    """Part 2 Step 4b: statistics by repository."""
    summary = summary_by_repository(conn)
    print("\n" + "=" * 72)
    print("PART 2 RESULTS - by repository")
    print("=" * 72)
    for rid, s in sorted(summary.items()):
        print(f"\nRepository {rid}: {s['name']}   ({s['total']} projects)")
        print("  Project types found:")
        for t in PROJECT_TYPES:
            n = s["types"].get(t, 0)
            if n:
                pct = 100 * n / s["total"] if s["total"] else 0
                print(f"    {t:<15} {n:>5}  ({pct:.1f}%)")
        if s["dominant_class"]:
            pct = 100 * s["dominant_count"] / s["total"] if s["total"] else 0
            print(f"  Dominant class: {s['dominant_class']} "
                  f"({s['dominant_count']} projects, {pct:.1f}%)")
            print("  Top 5 classes:")
            for name, n in s["classes"][:5]:
                print(f"    {n:>5}  {name}")
        else:
            print("  Dominant class: none - no project could be classified")
    print("\n" + "=" * 72)


def main():
    ap = argparse.ArgumentParser(description="QDArchive Part 2 - Classification")
    ap.add_argument("--no-files", action="store_true",
                    help="classify from metadata only, skip base-data extraction")
    ap.add_argument("--limit", type=int, default=None,
                    help="only process the first N projects (smoke test)")
    ap.add_argument("--reports-only", action="store_true",
                    help="skip merge/classify, just rebuild XLSX + PDF")
    ap.add_argument("--stats", action="store_true",
                    help="print the by-repository summary and exit")
    ap.add_argument("--no-reports", action="store_true",
                    help="run the pipeline but skip report generation")
    args = ap.parse_args()

    if args.stats or args.reports_only:
        conn = open_db()
    else:
        print("=" * 72)
        print("STEP 1  Merge student databases + remove duplicates")
        print("=" * 72)
        conn, stats = merge()

        print("\n" + "=" * 72)
        print("STEP 1  Derive PROJECT_TYPE from file types")
        print("=" * 72)
        assign_types(conn)

        print("\n" + "=" * 72)
        print("STEP 2+3  Classify projects and primary data files (ISIC Rev. 5)")
        print("=" * 72)
        run(conn, use_files=not args.no_files, limit=args.limit)

    if args.stats:
        print_summary(conn)
        conn.close()
        return

    print_summary(conn)

    if not args.no_reports:
        print("\n" + "=" * 72)
        print("STEP 4  Generate deliverables")
        print("=" * 72)
        from report.make_xlsx import build_xlsx
        from report.make_pdf import build_pdf
        build_xlsx(conn)
        build_pdf(conn)

    conn.close()
    print("\n[PART2] Done.")
    print(f"[PART2] DB   : {os.path.basename(OUT_DB)}")
    print("[PART2] Next : git tag classification-results && git push origin main --tags")


if __name__ == "__main__":
    main()
