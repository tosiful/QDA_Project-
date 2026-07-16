"""
classification/run_classification.py
Part 2 Step 3: run the classifier over the data.
Student: 23135689

    "Run the classifier on your data by project type
       - Once for QDA_PROJECT types of project
           - Classify the project (as the sum of its files) itself
           - Classify each primary data file as well
       - Once for QD_PROJECT types of project
           - Classify the project (as the sum of its files) itself
           - Classify each primary data file as well
     And by repository"

The professor names QDA_PROJECT and QD_PROJECT explicitly. We also classify
OTHER_PROJECT and NOT_A_PROJECT at project level, because Step 4b asks for a
class distribution per repository, and for the Sikt repository every project is
NOT_A_PROJECT - skipping them would leave that repository with an empty report.
Per-file classification is run only for the two named types, as specified.
"""

import sys

from . import tags as tags_mod
from . import text_extract
from .classifier import classify_file, classify_project
from .project_type import PROJECT_TYPES

# A file whose exact name appears in more than this many distinct projects is
# treated as shared administrative boilerplate rather than topical content.
#
# Measured on our data: 268 of 1076 primary data files (25%) are shared by more
# than two projects, and they are all things like terms_of_use.pdf,
# guidelines_for_publication.pdf, Confidentiality Declaration.pdf and
# KS-SF-13-004-EN.PDF - the Eurostat/IHSN paperwork that ships with every
# release. They describe the archive's licensing process, not the study, so
# feeding them into the project-level signal just adds the same noise to every
# project. They are excluded from the PROJECT-level text only; each one is still
# classified individually at file level, because the professor asks for every
# primary data file to be classified.
BOILERPLATE_MIN_PROJECTS = 3


def _keywords(conn, pid):
    return [r[0] for r in conn.execute(
        "SELECT keyword FROM KEYWORDS WHERE project_id=?", (pid,))]


def boilerplate_file_names(conn, threshold=BOILERPLATE_MIN_PROJECTS):
    """File names shared by more than `threshold` projects (see constant above)."""
    return {r[0] for r in conn.execute(
        """SELECT file_name FROM FILES
           GROUP BY file_name
           HAVING COUNT(DISTINCT project_id) > ?""", (threshold,))}


def _files(conn, pid):
    return conn.execute(
        "SELECT id, file_name, file_type, file_category FROM FILES WHERE project_id=?",
        (pid,)).fetchall()


def _store_project_classification(conn, pid, c):
    conn.execute(
        """INSERT OR REPLACE INTO PROJECT_CLASSIFICATION (
               project_id, primary_class, primary_class_name, primary_section,
               primary_section_name, primary_score, secondary_class,
               secondary_class_name, secondary_section, secondary_score,
               confidence, evidence, classified_on)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (pid, c.primary, c.primary_name, c.primary_section, c.primary_section_name,
         c.primary_score, c.secondary, c.secondary_name, c.secondary_section,
         c.secondary_score, c.confidence, c.evidence, c.basis))


def _store_file_classification(conn, file_id, pid, c):
    conn.execute(
        """INSERT OR REPLACE INTO FILE_CLASSIFICATION (
               file_id, project_id, primary_class, primary_class_name,
               primary_section, primary_score, secondary_class,
               secondary_class_name, secondary_score, confidence, evidence)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (file_id, pid, c.primary, c.primary_name, c.primary_section,
         c.primary_score, c.secondary, c.secondary_name, c.secondary_score,
         c.confidence, c.evidence))


def run(conn, use_files=True, verbose=True, limit=None):
    """
    Classify every project, and every primary data file of QDA_/QD_PROJECTs.

    use_files=False classifies from metadata only (fast path for testing).
    """
    projects = conn.execute(
        """SELECT id, repository_id, title, description, type,
                  download_repository_folder, download_project_folder
           FROM PROJECTS ORDER BY id""").fetchall()
    if limit:
        projects = projects[:limit]

    boilerplate = boilerplate_file_names(conn)
    if verbose and boilerplate:
        print(f"[CLASSIFY] ignoring {len(boilerplate)} shared boilerplate file "
              f"name(s) in project-level text")

    n_proj = n_files = n_unclassified = 0
    total = len(projects)

    for i, p in enumerate(projects, 1):
        pid = p["id"]
        kws = _keywords(conn, pid)
        files = _files(conn, pid)
        file_names = [f["file_name"] for f in files]
        file_types = [f["file_type"] for f in files]

        # ---- base data -----------------------------------------------------
        per_file_text = {}
        if use_files:
            per_file_text = text_extract.extract_project_text(
                p["download_repository_folder"], p["download_project_folder"],
                per_file=True)
        project_text = " ".join(
            t for name, t in per_file_text.items() if name not in boilerplate)

        # ---- the project as the sum of its files ---------------------------
        topical_names = [n for n in file_names if n not in boilerplate]
        c = classify_project(p["title"], p["description"], kws,
                             topical_names, project_text)
        _store_project_classification(conn, pid, c)
        if c.primary is None:
            n_unclassified += 1
        n_proj += 1

        # ---- each primary data file (QDA_PROJECT and QD_PROJECT only) ------
        if p["type"] in ("QDA_PROJECT", "QD_PROJECT"):
            for f in files:
                if f["file_category"] != "PRIMARY":
                    continue
                text = per_file_text.get(f["file_name"], "")
                fc = classify_file(f["file_name"], text, p["title"])
                _store_file_classification(conn, f["id"], pid, fc)
                n_files += 1

        # ---- search tags ---------------------------------------------------
        tags_mod.store_tags(conn, pid, tags_mod.tags_for_project(
            p["title"], p["description"], kws, file_types, c.primary))

        if verbose and (i % 25 == 0 or i == total):
            pct = 100 * i / total
            sys.stdout.write(f"\r[CLASSIFY] {i}/{total} projects ({pct:.0f}%)  "
                             f"files={n_files}")
            sys.stdout.flush()
        if i % 50 == 0:
            conn.commit()

    conn.commit()
    if verbose:
        print()
        print(f"[CLASSIFY] classified {n_proj} projects, {n_files} primary data files")
        print(f"[CLASSIFY] {n_unclassified} projects had too little evidence to classify")
    return {"projects": n_proj, "files": n_files, "unclassified": n_unclassified}


def summary_by_repository(conn):
    """Step 4b: which project types were found, how many, and the dominant class."""
    out = {}
    repos = conn.execute("SELECT id, name FROM REPOSITORIES ORDER BY id").fetchall()
    for rid, rname in repos:
        types = dict.fromkeys(PROJECT_TYPES, 0)
        for t, n in conn.execute(
                "SELECT type, COUNT(*) FROM PROJECTS WHERE repository_id=? GROUP BY 1",
                (rid,)):
            types[t] = n

        classes = conn.execute(
            """SELECT pc.primary_class_name, COUNT(*) n
               FROM PROJECT_CLASSIFICATION pc
               JOIN PROJECTS p ON p.id = pc.project_id
               WHERE p.repository_id=? AND pc.primary_class IS NOT NULL
               GROUP BY 1 ORDER BY n DESC""", (rid,)).fetchall()

        out[rid] = {
            "name": rname,
            "types": types,
            "total": sum(types.values()),
            "classes": [(c, n) for c, n in classes],
            "dominant_class": classes[0][0] if classes else None,
            "dominant_count": classes[0][1] if classes else 0,
        }
    return out
