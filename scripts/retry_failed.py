"""
scripts/retry_failed.py
Re-attempt all FAILED_SERVER_UNRESPONSIVE file downloads.

Usage (from project root):
    python scripts/retry_failed.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db.database import get_connection
from pipeline.downloader import download_file

DATA_ROOT = os.path.join(os.path.dirname(__file__), "..", "data")


def retry_failed():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT f.id, f.file_name, f.file_type,
               p.download_repository_folder,
               p.download_project_folder,
               p.project_url
        FROM   FILES f
        JOIN   PROJECTS p ON f.project_id = p.id
        WHERE  f.status = 'FAILED_SERVER_UNRESPONSIVE'
        """
    ).fetchall()
    conn.close()

    if not rows:
        print("[RETRY] No FAILED_SERVER_UNRESPONSIVE entries found.")
        return

    print(f"[RETRY] Retrying {len(rows)} file(s)...")

    for row in rows:
        file_id   = row["id"]
        file_name = row["file_name"]
        repo_f    = row["download_repository_folder"]
        proj_f    = row["download_project_folder"]
        proj_url  = row["project_url"]

        dest_path = os.path.join(DATA_ROOT, repo_f, proj_f, file_name)
        file_url  = f"{proj_url.rstrip('/')}/{file_name}"

        result     = download_file(file_url, dest_path)
        new_status = result["status"]

        conn2 = get_connection()
        conn2.execute("UPDATE FILES SET status = ? WHERE id = ?", (new_status, file_id))
        conn2.commit()
        conn2.close()

        print(f"  {file_name:40s}  →  {new_status}")

    print("[RETRY] Done.")


if __name__ == "__main__":
    retry_failed()
