"""
db/database.py
SQLite helper for QDArchive seeding project.
Student: 23135689
"""

import sqlite3
import os
from datetime import datetime, timezone

DB_NAME = "23135689-seeding.db"


def get_db_path():
    """Return absolute path to the DB file (always at project root)."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", DB_NAME)


def get_connection():
    """Open and return a connection with FK enforcement enabled."""
    conn = sqlite3.connect(get_db_path())
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all tables from schema.sql if they do not exist yet."""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        sql = f.read()
    conn = get_connection()
    try:
        conn.executescript(sql)
        conn.commit()
        print(f"[DB] Initialised: {get_db_path()}")
    finally:
        conn.close()


# ------------------------------------------------------------------
# Insert helpers – each returns the new row id
# ------------------------------------------------------------------

def insert_project(
    query_string,
    repository_id,
    repository_url,
    project_url,
    title,
    description="",
    language=None,
    doi=None,
    upload_date=None,
    version=None,
    download_repository_folder="",
    download_project_folder="",
    download_version_folder=None,
    download_method="API-CALL",
):
    """Insert one project row and return its new id."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO PROJECTS (
                query_string, repository_id, repository_url, project_url,
                version, title, description, language, doi,
                upload_date, download_date,
                download_repository_folder, download_project_folder,
                download_version_folder, download_method
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                query_string, repository_id, repository_url, project_url,
                version, title, description, language, doi,
                upload_date, now,
                download_repository_folder, download_project_folder,
                download_version_folder, download_method,
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def insert_file(project_id, file_name, file_type, status="SUCCEEDED"):
    """Insert one file row."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO FILES (project_id, file_name, file_type, status) VALUES (?,?,?,?)",
            (project_id, file_name, file_type, status),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def insert_keyword(project_id, keyword):
    """Insert one keyword row (skips blank values)."""
    if not keyword or not keyword.strip():
        return None
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO KEYWORDS (project_id, keyword) VALUES (?,?)",
            (project_id, keyword.strip()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def insert_person(project_id, name, role="UNKNOWN"):
    """Insert one person/role row (skips blank names)."""
    valid_roles = {"AUTHOR", "UPLOADER", "OWNER", "OTHER", "UNKNOWN"}
    if role not in valid_roles:
        role = "UNKNOWN"
    if not name or not name.strip():
        return None
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO PERSON_ROLE (project_id, name, role) VALUES (?,?,?)",
            (project_id, name.strip(), role),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def insert_license(project_id, license_str):
    """Insert one license row (skips blank values)."""
    if not license_str or not license_str.strip():
        return None
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO LICENSES (project_id, license) VALUES (?,?)",
            (project_id, license_str.strip()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def project_exists(project_url):
    """Return True if a project with this URL is already in the DB."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id FROM PROJECTS WHERE project_url = ?", (project_url,)
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def get_stats():
    """Return row counts for each main table."""
    conn = get_connection()
    try:
        stats = {}
        for table in ["PROJECTS", "FILES", "KEYWORDS", "PERSON_ROLE", "LICENSES"]:
            row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            stats[table] = row[0]
        return stats
    finally:
        conn.close()
