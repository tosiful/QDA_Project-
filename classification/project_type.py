"""
classification/project_type.py
Part 2 Step 1 (second half): derive PROJECT_TYPE from the file types.
Student: 23135689

    "Use the file types to derive the PROJECT_TYPE
       - QDA_PROJECT if there is a file with QDA file extension
       - QD_PROJECT if not a QDA_PROJECT and there are primary data files
       - OTHER_PROJECT if not a QD_PROJECT and there are valid data files
       - NOT_A_PROJECT if nothing can be derived about file types"

The rule is applied literally, as a strict cascade.

Two judgement calls, both documented in the README:

1. A file's TYPE is known even when the DOWNLOAD failed. IHSN publishes the
   .sav microdata behind a login wall, so those rows are
   FAILED_LOGIN_REQUIRED - but the extension still tells us what the project
   contains, and the professor's rule keys on file types, not on download
   success. So all file rows with a recognised extension count.

2. Sikt's rows are the opposite case: Part 1 could not see any file listing at
   all and wrote a single placeholder row 'restricted_data' with type
   'unknown'. That is literally "nothing can be derived about file types", so
   those projects become NOT_A_PROJECT.
"""

from . import filetypes

PROJECT_TYPES = ("QDA_PROJECT", "QD_PROJECT", "OTHER_PROJECT", "NOT_A_PROJECT")


def derive_project_type(file_types):
    """
    Apply the professor's cascade to an iterable of file extensions.

    >>> derive_project_type(["pdf", "sav"])
    'QD_PROJECT'
    >>> derive_project_type(["qdpx", "pdf"])
    'QDA_PROJECT'
    >>> derive_project_type(["sav", "xml"])
    'OTHER_PROJECT'
    >>> derive_project_type(["unknown"])
    'NOT_A_PROJECT'
    >>> derive_project_type([])
    'NOT_A_PROJECT'
    """
    cats = {filetypes.category(ft) for ft in file_types}
    if "QDA" in cats:
        return "QDA_PROJECT"
    if "PRIMARY" in cats:
        return "QD_PROJECT"
    if "OTHER" in cats:
        return "OTHER_PROJECT"
    return "NOT_A_PROJECT"


def assign_types(conn, verbose=True):
    """Set PROJECTS.type for every project in the classification DB."""
    counts = dict.fromkeys(PROJECT_TYPES, 0)

    rows = conn.execute("SELECT id FROM PROJECTS").fetchall()
    for (pid,) in rows:
        types = [r[0] for r in conn.execute(
            "SELECT file_type FROM FILES WHERE project_id=?", (pid,))]
        ptype = derive_project_type(types)
        conn.execute("UPDATE PROJECTS SET type=? WHERE id=?", (ptype, pid))
        counts[ptype] += 1

    # Backfill file_category for any row the merger did not set.
    for fid, ftype in conn.execute(
            "SELECT id, file_type FROM FILES WHERE file_category IS NULL").fetchall():
        conn.execute("UPDATE FILES SET file_category=? WHERE id=?",
                     (filetypes.category(ftype), fid))

    conn.commit()
    if verbose:
        print("[TYPE] PROJECT_TYPE distribution:")
        for t in PROJECT_TYPES:
            print(f"        {t:<15} {counts[t]:>5}")
    return counts


def type_by_repository(conn):
    """Return {repository_id: {project_type: count}} for the report."""
    out = {}
    for rid, ptype, n in conn.execute(
            "SELECT repository_id, type, COUNT(*) FROM PROJECTS GROUP BY 1,2"):
        out.setdefault(rid, dict.fromkeys(PROJECT_TYPES, 0))[ptype] = n
    return out
