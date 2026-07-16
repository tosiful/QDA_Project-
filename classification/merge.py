"""
classification/merge.py
Part 2 Step 1 (first half): merge student databases into one and remove
duplicates.
Student: 23135689

    "Merge all student databases into one (for yourself) to work on
     - Identify and remove duplicates, if possible
     Optionally, you can merge your data with other students"

The merger accepts any number of Part 1 seeding databases. By default it picks
up every *-seeding.db in the repository root, so dropping another student's DB
next to ours is enough to merge it in - no code change needed.

DEDUPLICATION POLICY
--------------------
Deciding what counts as a duplicate is the interesting part, and the naive rule
(same title => duplicate) is wrong for this data. Measured on our own DB:

  * 86 IHSN projects share a title with another project. They are NOT
    duplicates. "Enterprise Survey 2006" (x17) and "European Union Statistics
    on Income and Living Conditions 2008-2011" (x27) are separate per-country
    studies that happen to carry a generic title; each has its own NADA catalog
    id. Collapsing them by title would have deleted 86 real projects.

  * Sikt exposes the same study under several study numbers (NSD0639-1,
    NSD0639-3, ...). Those are distinct sub-studies with distinct DOIs, not
    duplicates.

  * The real duplicates are same-study/different-version rows: NSD3314 v1 and
    NSD3314 v2 carry DOIs .../nsd-nsd3314-v1 and .../nsd-nsd3314-v2. Same
    study, two versions, one project.

So identity is established, in order:
  1. normalised DOI with the trailing version suffix stripped ("version family")
  2. repository + project_url
  3. repository + download_project_folder + normalised title

Within a version family we keep the highest version and record the dropped rows
in the DUPLICATES table so the decision is auditable.
"""

import glob
import os
import re
import sqlite3
from datetime import datetime, timezone

from . import filetypes

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT_DB = os.path.join(ROOT, "23135689-sq26-classification.db")
SCHEMA = os.path.join(ROOT, "db", "classification_schema.sql")


# ---------------------------------------------------------------------------
# identity helpers
# ---------------------------------------------------------------------------

_DOI_PREFIX = re.compile(r"^https?://(dx\.)?doi\.org/", re.I)
_VERSION_SUFFIX = re.compile(r"-v(\d+)$", re.I)


def normalise_doi(doi):
    """Strip the resolver prefix and lowercase. Returns '' for empty input."""
    if not doi:
        return ""
    return _DOI_PREFIX.sub("", doi.strip().lower()).rstrip("/")


def doi_family(doi):
    """
    Return (family, version) for a DOI.

    'https://doi.org/10.18712/nsd-nsd3314-v2' -> ('10.18712/nsd-nsd3314', 2)

    The family is the study identity; the version orders rows within it.
    A DOI with no version suffix gets version 0.
    """
    norm = normalise_doi(doi)
    if not norm:
        return "", 0
    m = _VERSION_SUFFIX.search(norm)
    if m:
        return norm[: m.start()], int(m.group(1))
    return norm, 0


def normalise_title(title):
    if not title:
        return ""
    return re.sub(r"\s+", " ", title.strip().lower())


def identity_key(row):
    """
    Identity of a project across databases.

    Falls back through DOI family -> project_url -> folder+title so that rows
    without a DOI (all of IHSN) still get a stable key.
    """
    fam, _ = doi_family(row["doi"])
    if fam:
        return ("doi", fam)
    if row["project_url"]:
        return ("url", row["repository_id"], row["project_url"].strip().lower())
    return ("folder", row["repository_id"],
            (row["download_project_folder"] or "").lower(),
            normalise_title(row["title"]))


def _richness(conn, project_id):
    """How much content a row carries; used to break ties within a family."""
    return conn.execute(
        "SELECT COUNT(*) FROM FILES WHERE project_id=?", (project_id,)
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# merge
# ---------------------------------------------------------------------------

def find_source_dbs():
    """Every Part 1 seeding DB in the repo root, sorted for determinism."""
    return sorted(glob.glob(os.path.join(ROOT, "*-seeding.db")))


def init_output_db(path=OUT_DB):
    if os.path.exists(path):
        os.remove(path)
    for suffix in ("-wal", "-shm"):
        side = path + suffix
        if os.path.exists(side):
            os.remove(side)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    with open(SCHEMA, encoding="utf-8") as fh:
        conn.executescript(fh.read())
    conn.commit()
    return conn


def merge(source_dbs=None, out_path=OUT_DB, verbose=True):
    """
    Merge the given seeding DBs into a fresh classification DB.

    Returns (out_conn, stats_dict).
    """
    source_dbs = source_dbs or find_source_dbs()
    if not source_dbs:
        raise SystemExit("[MERGE] no *-seeding.db found in repository root")

    out = init_output_db(out_path)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # candidates[identity] = list of (src_name, row, file_count)
    candidates = {}
    repositories = {}

    for src in source_dbs:
        name = os.path.basename(src)
        src_conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
        src_conn.row_factory = sqlite3.Row

        for r in src_conn.execute("SELECT * FROM REPOSITORIES"):
            repositories[r["id"]] = (r["name"], r["url"])

        rows = list(src_conn.execute("SELECT * FROM PROJECTS"))
        for row in rows:
            key = identity_key(row)
            candidates.setdefault(key, []).append(
                (name, dict(row), _richness(src_conn, row["id"]), src)
            )

        out.execute(
            "INSERT OR REPLACE INTO SOURCE_DATABASES (file_name, merged_on, project_count)"
            " VALUES (?,?,?)", (name, now, len(rows)))
        if verbose:
            print(f"[MERGE] {name}: {len(rows)} projects")
        src_conn.close()

    for rid, (rname, rurl) in sorted(repositories.items()):
        out.execute("INSERT OR REPLACE INTO REPOSITORIES (id,name,url) VALUES (?,?,?)",
                    (rid, rname, rurl))

    # ---- pick a winner per identity, copy it, log the losers ---------------
    kept = dropped = 0
    for key, members in candidates.items():
        # highest DOI version first; then most files; then lowest source id
        members.sort(key=lambda m: (doi_family(m[1]["doi"])[1], m[2], -m[1]["id"]),
                     reverse=True)
        winner_src, winner, _, winner_path = members[0]
        new_id = _copy_project(out, winner, winner_src, winner_path)
        kept += 1

        for loser_src, loser, _, _ in members[1:]:
            reason = ("same DOI version family - kept highest version"
                      if key[0] == "doi" else
                      "same project identity across databases")
            out.execute(
                "INSERT INTO DUPLICATES (kept_project_id, dropped_source_db,"
                " dropped_source_id, dropped_project_url, dropped_doi, reason)"
                " VALUES (?,?,?,?,?,?)",
                (new_id, loser_src, loser["id"], loser["project_url"],
                 loser["doi"], reason))
            dropped += 1

    out.commit()
    stats = {
        "source_dbs": len(source_dbs),
        "projects_in": sum(len(v) for v in candidates.values()),
        "projects_kept": kept,
        "duplicates_removed": dropped,
    }
    if verbose:
        print(f"[MERGE] {stats['projects_in']} in -> {kept} kept, "
              f"{dropped} duplicates removed")
    return out, stats


def _copy_project(out, row, src_name, src_path):
    """Copy one project row plus its children into the output DB."""
    cur = out.execute(
        """INSERT INTO PROJECTS (
               query_string, repository_id, repository_url, project_url, version,
               title, description, language, doi, upload_date, download_date,
               download_repository_folder, download_project_folder,
               download_version_folder, download_method, source_db, source_project_id)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (row["query_string"], row["repository_id"], row["repository_url"],
         row["project_url"], row["version"], row["title"], row["description"],
         row["language"], row["doi"], row["upload_date"], row["download_date"],
         row["download_repository_folder"], row["download_project_folder"],
         row["download_version_folder"], row["download_method"],
         src_name, row["id"]))
    new_id = cur.lastrowid

    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    try:
        for f in src.execute("SELECT * FROM FILES WHERE project_id=?", (row["id"],)):
            out.execute(
                "INSERT INTO FILES (project_id,file_name,file_type,status,file_category)"
                " VALUES (?,?,?,?,?)",
                (new_id, f["file_name"], f["file_type"], f["status"],
                 filetypes.category(f["file_type"])))
        for k in src.execute("SELECT * FROM KEYWORDS WHERE project_id=?", (row["id"],)):
            out.execute("INSERT INTO KEYWORDS (project_id,keyword) VALUES (?,?)",
                        (new_id, k["keyword"]))
        for p in src.execute("SELECT * FROM PERSON_ROLE WHERE project_id=?", (row["id"],)):
            out.execute("INSERT INTO PERSON_ROLE (project_id,name,role) VALUES (?,?,?)",
                        (new_id, p["name"], p["role"]))
        for l in src.execute("SELECT * FROM LICENSES WHERE project_id=?", (row["id"],)):
            out.execute("INSERT INTO LICENSES (project_id,license) VALUES (?,?)",
                        (new_id, l["license"]))
    finally:
        src.close()
    return new_id


if __name__ == "__main__":
    conn, stats = merge()
    print(stats)
    conn.close()
