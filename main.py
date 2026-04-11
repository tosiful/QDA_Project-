"""
main.py – QDArchive Seeding Pipeline
Student: 23135689

Usage:
    python main.py                        # Run full pipeline (IHSN + Sikt)
    python main.py --ihsn-only            # IHSN only
    python main.py --sikt-only            # Sikt only
    python main.py --stats                # Print DB stats and exit
    python main.py --export               # Export CSVs and exit
    python main.py --max-projects 100     # Limit projects per scraper
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from db.database          import init_db, get_stats
from scrapers.ihsn_scraper import scrape_ihsn
from scrapers.sikt_scraper import scrape_sikt
from export.export_csv     import export_all


def print_stats():
    stats = get_stats()
    print("\n=== Database Statistics ===")
    for table, count in stats.items():
        print(f"  {table:<15}  {count:>6} rows")
    print("===========================\n")


def main():
    parser = argparse.ArgumentParser(description="QDArchive Seeding Pipeline – Student 23135689")
    parser.add_argument("--ihsn-only",    action="store_true", help="Run only IHSN scraper")
    parser.add_argument("--sikt-only",    action="store_true", help="Run only Sikt scraper")
    parser.add_argument("--stats",        action="store_true", help="Print DB stats and exit")
    parser.add_argument("--export",       action="store_true", help="Export CSVs and exit")
    parser.add_argument("--max-projects", type=int, default=300,
                        help="Max projects per scraper (default: 300)")
    args = parser.parse_args()

    # ── 1. Initialise the database ─────────────────────────────────────────
    print("[MAIN] Initialising database...")
    init_db()

    if args.stats:
        print_stats()
        return

    if args.export:
        export_all()
        return

    # ── 2. Run scrapers ────────────────────────────────────────────────────
    if not args.sikt_only:
        print("\n" + "=" * 60)
        print("[MAIN] Starting IHSN scraper (download_method = API-CALL)...")
        print("=" * 60)
        scrape_ihsn(max_projects=args.max_projects)

    if not args.ihsn_only:
        print("\n" + "=" * 60)
        print("[MAIN] Starting Sikt scraper  (download_method = SCRAPING)...")
        print("=" * 60)
        scrape_sikt(max_projects=args.max_projects)

    # ── 3. Stats + export ──────────────────────────────────────────────────
    print_stats()
    export_all()

    print("\n[MAIN] Pipeline complete.")
    print("[MAIN] DB file   : 23135689-seeding.db")
    print("[MAIN] Next step : git tag part-1-release && git push origin main --tags")


if __name__ == "__main__":
    main()
