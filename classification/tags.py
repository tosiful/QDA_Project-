"""
classification/tags.py
Part 2 Step 2: "Also consider creating tags for searching".
Student: 23135689

Search tags are a flat, normalised, deduplicated vocabulary attached to each
project. They exist so QDArchive can offer faceted search over the seeded
projects without re-reading the files.

Tags come from five sources, recorded in TAGS.source so their provenance stays
visible:

  KEYWORD  - the repository's own keywords, normalised. Part 1 deliberately
             stored keywords verbatim ("do not change the data during
             acquisition"), which left compound strings like
             "interlanguage pragmatics, EFL learners, scoping review" sitting in
             a single row. Part 2 is where that gets cleaned up, so compound
             strings are split on commas/semicolons here.
  ISIC     - the assigned division and its parent section, so a class is
             directly searchable.
  FILETYPE - the distinct file extensions present in the project.
  METHOD   - qualitative/quantitative method markers detected in the metadata.
  TITLE    - salient multi-word phrases from the title.
"""

import re

from .isic import DIVISIONS

_SPLIT = re.compile(r"[,;/|]+")
_NONWORD = re.compile(r"[^\w\s-]+", re.UNICODE)
_WS = re.compile(r"\s+")

# Method markers worth searching on. The whole point of QDArchive is finding
# qualitative work, so these are recorded explicitly rather than left implicit.
METHOD_MARKERS = {
    "qualitative": ("qualitative", "qualitative data", "qualitative research"),
    "quantitative": ("quantitative",),
    "interview": ("interview", "in-depth interview", "semi-structured"),
    "focus-group": ("focus group", "focus-group", "fgd"),
    "ethnography": ("ethnography", "ethnographic", "participant observation"),
    "case-study": ("case study",),
    "content-analysis": ("content analysis", "thematic analysis", "coding frame"),
    "longitudinal": ("longitudinal", "panel study", "cohort"),
    "mixed-methods": ("mixed method", "mixed-methods"),
}

STOP_TAGS = {
    "and", "the", "of", "for", "in", "on", "with", "a", "an", "to", "by",
    "data", "survey", "study", "report", "n/a", "na", "none", "other",
}


def normalise_tag(raw):
    """Lowercase, strip punctuation, collapse whitespace, hyphenate."""
    if not raw:
        return ""
    t = _NONWORD.sub(" ", str(raw).lower())
    t = _WS.sub(" ", t).strip()
    if not t or t in STOP_TAGS or len(t) < 2:
        return ""
    if len(t) > 60:
        return ""
    return t.replace(" ", "-")


def split_compound(keyword):
    """Split a compound keyword string into its parts."""
    return [p.strip() for p in _SPLIT.split(keyword or "") if p.strip()]


def tags_for_project(title, description, keywords, file_types, isic_code):
    """
    Build the tag set for one project.

    Returns a list of (tag, source) pairs, deduplicated, order-stable.
    """
    out = []
    seen = set()

    def add(tag, source):
        t = normalise_tag(tag)
        if t and t not in seen:
            seen.add(t)
            out.append((t, source))

    for kw in keywords or []:
        for part in split_compound(kw):
            add(part, "KEYWORD")

    if isic_code and isic_code in DIVISIONS:
        d = DIVISIONS[isic_code]
        add(f"isic-{d.code}", "ISIC")
        add(d.title, "ISIC")
        add(f"isic-section-{d.section}", "ISIC")

    for ft in sorted(set(file_types or [])):
        if ft and ft != "unknown":
            add(f"filetype-{ft}", "FILETYPE")

    haystack = f"{title or ''} {description or ''}".lower()
    for marker, needles in METHOD_MARKERS.items():
        if any(n in haystack for n in needles):
            add(marker, "METHOD")

    return out


def store_tags(conn, project_id, tag_pairs):
    for tag, source in tag_pairs:
        conn.execute(
            "INSERT OR IGNORE INTO TAGS (project_id, tag, source) VALUES (?,?,?)",
            (project_id, tag, source))
