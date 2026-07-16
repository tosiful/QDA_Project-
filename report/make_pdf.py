"""
report/make_pdf.py
Part 2 Results Step 4d: the PDF report.
Student: 23135689

    "Create a PDF (the report) summarizing the results, with the following
     structure
       1. Repository
          a. Histogram of primary classes identified
             i.   Use the full class name as the bin name
             ii.  Add the count as a number on top of the visualizing bar
             iii. Please use vector graphics for any graphics so that one can
                  zoom in
          b. Rank-ordered list of classes in table format, starting with most
             common class
             i.  Include only the top twenty classes
             ii. For each class, provide the count
          c. Any comments you may have on your findings
       2. Continue with next repository"

The structure above is followed literally, one section per repository.

VECTOR GRAPHICS
---------------
The whole document is written through matplotlib's PDF backend, so every bar,
rule and glyph is vector - zooming in never pixelates. pdf.fonttype=42 embeds
real TrueType fonts rather than tracing glyphs as filled paths, which keeps the
text selectable and searchable in the submitted PDF.
"""

import os
import textwrap
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42   # embed TrueType: real text, not paths
matplotlib.rcParams["ps.fonttype"] = 42
matplotlib.rcParams["font.family"] = "DejaVu Sans"

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from classification.project_type import PROJECT_TYPES
from classification.run_classification import summary_by_repository

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT_PDF = os.path.join(ROOT, "23135689-sq26-classification-report.pdf")

STUDENT_ID = "23135689"
A4_LANDSCAPE = (11.69, 8.27)

INK = "#1F3864"
ACCENT = "#2E75B6"
GREY = "#595959"


# ---------------------------------------------------------------------------
# page helpers
# ---------------------------------------------------------------------------

TOP_Y = 0.94
BOTTOM_Y = 0.06
LINE_H = 0.033
HEAD_H = 0.045
TITLE_H = 0.07


def _text_page(pdf, lines, title=None, size=10.5, mono=False):
    """
    Render text lines, paginating automatically.

    This MUST paginate rather than clip. The first version stopped emitting once
    it ran out of vertical space, which silently truncated the longest and most
    important pages - the per-repository comments lost their last two paragraphs
    mid-sentence, and the method page lost its ending. Content that does not fit
    continues on a "(continued)" page instead of disappearing.
    """
    if not lines:
        lines = [""]

    pages = []
    current = []
    y = TOP_Y - (TITLE_H if title else 0.0)
    for line in lines:
        h = HEAD_H if line.startswith("## ") else LINE_H
        if y - h < BOTTOM_Y and current:
            pages.append(current)
            current = []
            # continuation pages still carry a title, so reserve its space too
            y = TOP_Y - (TITLE_H if title else 0.0)
        current.append(line)
        y -= h
    if current:
        pages.append(current)

    for i, page_lines in enumerate(pages):
        fig = plt.figure(figsize=A4_LANDSCAPE)
        y = TOP_Y
        if title:
            heading = title if i == 0 else f"{title} (continued)"
            fig.text(0.06, y, heading, fontsize=17, fontweight="bold", color=INK)
            y -= TITLE_H
        for line in page_lines:
            if line.startswith("## "):
                fig.text(0.06, y, line[3:], fontsize=12.5, fontweight="bold",
                         color=ACCENT)
                y -= HEAD_H
                continue
            style = {"family": "DejaVu Sans Mono"} if mono else {}
            fig.text(0.06, y, line, fontsize=size, color="#000000", **style)
            y -= LINE_H
        pdf.savefig(fig)
        plt.close(fig)


def _title_page(pdf, summary, totals):
    fig = plt.figure(figsize=A4_LANDSCAPE)
    fig.text(0.5, 0.72, "Seeding QDArchive", fontsize=30, fontweight="bold",
             color=INK, ha="center")
    fig.text(0.5, 0.645, "Part 2: Data Classification", fontsize=20,
             color=ACCENT, ha="center")
    fig.text(0.5, 0.575, "Classification results by repository (ISIC Rev. 5)",
             fontsize=12.5, color=GREY, ha="center")

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    meta = [
        f"Student ID:  {STUDENT_ID}",
        f"Course:      Seeding QDArchive - Applied Software Engineering Seminar / Project",
        f"Professor:   Dirk Riehle, FAU Erlangen-Nurnberg",
        f"Repositories: " + ", ".join(f"{rid} = {s['name']}" for rid, s in sorted(summary.items())),
        f"Projects classified: {totals['projects']}   Primary data files classified: {totals['files']}",
        f"Taxonomy:    ISIC Rev. 5 (22 sections, 87 divisions), classified to division level",
        f"Generated:   {generated}",
    ]
    y = 0.44
    for line in meta:
        fig.text(0.5, y, line, fontsize=11, ha="center", color="#000000")
        y -= 0.042
    pdf.savefig(fig)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 1a. histogram
# ---------------------------------------------------------------------------

def _histogram_page(pdf, repo_name, rid, classes):
    """
    Vertical bar histogram: full ISIC class name as the bin name, count on top.

    The figure is sized to the number of bins rather than to a fixed page, so
    the bars keep a readable pitch. ISIC division names run up to ~130
    characters, so bin labels are wrapped and rotated; the output is vector, so
    a reader can zoom in on any label.
    """
    if not classes:
        _text_page(pdf, ["No project in this repository could be assigned an "
                         "ISIC class.",
                         "See the comments section for why."],
                   title=f"{rid}. {repo_name} - a. Histogram of primary classes")
        return

    names = [c for c, _ in classes]
    counts = [n for _, n in classes]

    width = max(11.69, 0.62 * len(names) + 3.0)
    fig, ax = plt.subplots(figsize=(width, 8.6))

    bars = ax.bar(range(len(names)), counts, color=ACCENT, edgecolor=INK,
                  linewidth=0.6, width=0.72)

    # ii. the count as a number on top of each bar
    for bar, n in zip(bars, counts):
        ax.annotate(str(n),
                    xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom", fontsize=9.5, fontweight="bold",
                    color=INK)

    # i. full class name as the bin name
    labels = ["\n".join(textwrap.wrap(n, 34)) for n in names]
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(labels, rotation=90, fontsize=7.6, ha="center")

    ax.set_ylabel("Number of projects", fontsize=11, color=INK)
    ax.set_title(f"Repository {rid} ({repo_name}) - histogram of primary ISIC Rev. 5 classes\n"
                 f"{sum(counts)} classified projects across {len(names)} classes",
                 fontsize=13, fontweight="bold", color=INK, pad=14)
    ax.set_ylim(0, max(counts) * 1.16)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    ax.set_axisbelow(True)
    # bbox_inches="tight" crops to the rotated bin labels, whose depth depends on
    # how long the ISIC names are; a fixed margin either clips them or leaves a
    # band of dead space.
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 1b. rank-ordered top-20 table
# ---------------------------------------------------------------------------

def _table_page(pdf, repo_name, rid, classes, total_classified):
    top = classes[:20]
    fig = plt.figure(figsize=A4_LANDSCAPE)
    fig.text(0.06, 0.94, f"{rid}. {repo_name} - b. Rank-ordered classes (top 20)",
             fontsize=16, fontweight="bold", color=INK)
    fig.text(0.06, 0.895,
             f"{len(classes)} distinct ISIC Rev. 5 divisions identified; "
             f"showing the {len(top)} most common. Percentages are of the "
             f"{total_classified} classified projects in this repository.",
             fontsize=9.5, color=GREY)

    if not top:
        fig.text(0.06, 0.8, "No classes identified.", fontsize=11)
        pdf.savefig(fig)
        plt.close(fig)
        return

    rows = []
    for i, (name, n) in enumerate(top, start=1):
        pct = 100 * n / total_classified if total_classified else 0
        rows.append([str(i), name, str(n), f"{pct:.1f}%"])

    ax = fig.add_axes([0.06, 0.06, 0.88, 0.80])
    ax.axis("off")
    table = ax.table(cellText=rows,
                     colLabels=["Rank", "ISIC Rev. 5 class (full name)", "Count", "Share"],
                     colWidths=[0.07, 0.72, 0.10, 0.11],
                     cellLoc="left", loc="upper center")
    table.auto_set_font_size(False)
    table.set_fontsize(8.6)
    table.scale(1, 1.42)

    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#BFBFBF")
        cell.set_linewidth(0.5)
        # Cell.PAD defaults to 0.1, i.e. a 10% indent of the column width. On the
        # wide class-name column that pushed the text far enough right to read as
        # centred, so it is tightened here.
        cell.PAD = 0.02
        # matplotlib positions cell text from the TEXT's horizontal alignment
        # (Cell._set_text_position reads self._text.get_horizontalalignment()),
        # so alignment must be set via set_text_props, not on the cell.
        cell.set_text_props(ha="center" if c in (0, 2, 3) else "left")
        if r == 0:
            cell.set_facecolor(INK)
            cell.set_text_props(color="white", fontweight="bold")
        elif r % 2 == 0:
            cell.set_facecolor("#F2F6FB")

    pdf.savefig(fig)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 1c. comments
# ---------------------------------------------------------------------------

def _comments_page(pdf, rid, s, comments):
    lines = []
    total = s["total"]
    lines.append("## Project types found")
    for t in PROJECT_TYPES:
        n = s["types"].get(t, 0)
        pct = 100 * n / total if total else 0
        lines.append(f"    {t:<16} {n:>5}   ({pct:.1f}% of {total} projects)")
    lines.append("")
    if s["dominant_class"]:
        pct = 100 * s["dominant_count"] / total if total else 0
        lines.append(f"    Dominant class: {s['dominant_class']}")
        lines.append(f"                    {s['dominant_count']} projects ({pct:.1f}%)")
    else:
        lines.append("    Dominant class: none - no project could be classified")
    lines.append("")
    lines.append("## Comments on the findings")
    for para in comments:
        for line in textwrap.wrap(para, 118):
            lines.append(line)
        lines.append("")

    _text_page(pdf, lines, title=f"{rid}. {s['name']} - c. Comments on the findings",
               size=9.6)


def _comments_for(rid, s, conn):
    """Repository-specific commentary, with the numbers filled in from the DB."""
    total = s["total"]
    types = s["types"]

    if s["name"] == "ihsn":
        qd = types.get("QD_PROJECT", 0)
        other = types.get("OTHER_PROJECT", 0)
        n_classes = len(s["classes"])
        top3 = ", ".join(f"{c} ({n})" for c, n in s["classes"][:3])
        return [
            f"Not a single QDA_PROJECT was found. Across all {total} IHSN projects there is no file "
            f"carrying a QDA extension (.qdpx, .nvp, .mx24, .atlproj or any other in our registry). "
            f"IHSN is a catalogue of quantitative household and enterprise microdata: what it "
            f"publishes are SPSS/Stata data files, PDF questionnaires and DDI codebooks. Projects "
            f"whose description mentions 'qualitative' almost always mean a qualitative component "
            f"inside a fundamentally quantitative survey, not an archived qualitative analysis.",

            f"{qd} projects ({100*qd/total:.0f}%) are QD_PROJECT and {other} ({100*other/total:.0f}%) "
            f"are OTHER_PROJECT. The split is decided almost entirely by whether the project ships a "
            f"PDF: questionnaires, reports and manuals are primary data files under the professor's "
            f"slide 13 definition, so a project with any PDF becomes QD_PROJECT. The "
            f"{other} OTHER_PROJECTs are those publishing only .sav microdata, DDI/XML and JSON "
            f"metadata with no document attached.",

            f"The classifier identified {n_classes} distinct ISIC Rev. 5 divisions. The most common "
            f"are {top3}. This matches what the IHSN catalogue is for: development-economics survey "
            f"programmes concentrated in agriculture, health, education and public administration, "
            f"funded by the World Bank and national statistics offices.",

            f"Confidence is strongly bimodal and worth reading alongside the class. Where the title "
            f"names the domain ('Water Sector 2013', 'School Conditions Survey 2016') confidence "
            f"sits around 0.9. Where the title is generic ('Vulnerability and Shocks Survey 2008') "
            f"the class is carried by the file text alone and confidence falls to ~0.25. The "
            f"confidence column in PROJECT_CLASSIFICATION records this, and the evidence column "
            f"names the terms that drove every decision.",

            f"The hardest systematic problem is that a general household survey genuinely spans many "
            f"ISIC divisions at once. A living-standards survey asks about crops, schooling, illness "
            f"and employment in the same instrument, so forcing a single primary class onto it is "
            f"lossy by construction. That is exactly what the secondary_class column is for, and it "
            f"is populated wherever a second theme reaches 25% of the primary score.",
        ]

    if s["name"] == "sikt":
        na = types.get("NOT_A_PROJECT", 0)
        n_classes = len(s["classes"])
        top3 = ", ".join(f"{c} ({n})" for c, n in s["classes"][:3]) or "n/a"
        return [
            f"All {na} Sikt projects classify as NOT_A_PROJECT. This is a data access problem, not a "
            f"classifier failure, and it is the single most important finding for this repository. "
            f"Sikt does not expose a file listing without an authenticated data order: every dataset "
            f"must be formally requested through the Sikt web interface with an institutional "
            f"account and a data usage agreement. Part 1 could therefore record only a placeholder "
            f"file row with file_type 'unknown' per project.",

            f"The professor's rule is 'NOT_A_PROJECT if nothing can be derived about file types'. "
            f"With every file typed 'unknown', literally nothing can be derived, so the cascade "
            f"terminates there. We deliberately did not guess a type from the metadata: inventing "
            f"file types we never observed would produce a better-looking distribution built on "
            f"fabricated evidence.",

            f"The ISIC classification below is therefore metadata-only (title, description and "
            f"keywords from DataCite), with no base-data contribution - PROJECT_CLASSIFICATION."
            f"classified_on records this as METADATA rather than METADATA+FILES. It is still "
            f"informative: {n_classes} divisions were identified, led by {top3}. Sikt/NSD is the "
            f"Norwegian national archive for social science survey data, so the concentration in "
            f"public administration, health and education is what one would expect.",

            f"Because Sikt's metadata is rich but its files are unreachable, this repository is a "
            f"poor seeding candidate under the current access model even though its content is a "
            f"strong topical match for QDArchive. Seeding it would require an institutional data "
            f"agreement with Sikt rather than better scraping.",
        ]

    return ["No repository-specific commentary."]


# ---------------------------------------------------------------------------
# method + closing pages
# ---------------------------------------------------------------------------

def _method_page(pdf):
    lines = [
        "## Taxonomy",
        "ISIC Rev. 5 (International Standard Industrial Classification of All Economic Activities),",
        "the official UNSD structure file, vendored in classification/resources/isic_rev5_structure.csv.",
        "22 sections (A-V) and 87 divisions. Per the brief, classification goes down two levels:",
        "every class in this report is a DIVISION, and its parent section is stored alongside it.",
        "",
        "## Classifier",
        "A weighted-lexicon scorer over both the base data (the files) and the metadata.",
        "Each ISIC division carries diagnostic terms; each field votes for divisions; the fields are",
        "combined with field weights  title 5 > keywords 4 > description 3 > file names 2 > file text 1.",
        "",
        "Each field's votes are normalised to a distribution BEFORE its weight is applied. Without",
        "this, long questionnaire PDFs outvoted titles on sheer volume: every household survey has an",
        "education and a health module regardless of its topic, so 'Water Sector 2013' was classified",
        "as Education. Normalising makes a 300-page PDF and a 5-word title carry exactly the weight",
        "the table above assigns them.",
        "",
        "Shared administrative boilerplate (terms_of_use.pdf, guidelines_for_publication.pdf, and",
        "similar files appearing in more than 3 projects - 268 of 1076 primary files, 25%) is excluded",
        "from the project-level signal. It describes the archive's licensing process, not the study.",
        "",
        "The classifier is rule-based, not an LLM: it is deterministic, reproducible by anyone who",
        "clones the repository, needs no API key, and every decision is auditable. The evidence column",
        "of PROJECT_CLASSIFICATION names the exact terms that produced each class.",
        "",
        "## Honesty of the numbers",
        "Nothing in this report is inferred where it was not observed. Projects with too little",
        "evidence are left unclassified rather than given a plausible-looking label, and Sikt's",
        "NOT_A_PROJECT result is reported as measured rather than patched with guessed file types.",
    ]
    _text_page(pdf, lines, title="Method", size=9.6)


def _distribution_page(pdf, summary):
    """The professor's slide 29 grid: one distribution per (repository, project type)."""
    lines = [
        "Slide 29 asks for one distribution per repository x project type cell.",
        "",
    ]
    header = f"    {'Repository':<14}" + "".join(f"{t:<17}" for t in PROJECT_TYPES)
    lines.append(header)
    lines.append("    " + "-" * (14 + 17 * len(PROJECT_TYPES)))
    for rid, s in sorted(summary.items()):
        row = f"    {str(rid) + ' ' + s['name']:<14}"
        for t in PROJECT_TYPES:
            row += f"{s['types'].get(t, 0):<17}"
        lines.append(row)
    lines.append("")
    lines.append("## What this means for the report")
    lines.append("The professor's grid names QDA_PROJECT and QD_PROJECT as the cells to report on.")
    lines.append("In our data three of those four cells are empty:")
    lines.append("")
    lines.append("    QDA_PROJECT x ihsn = 0     no QDA file extension exists anywhere in the archive")
    lines.append("    QDA_PROJECT x sikt = 0     file types are unknowable without a data order")
    lines.append("    QD_PROJECT  x sikt = 0     same reason")
    lines.append("    QD_PROJECT  x ihsn = 267   the only populated cell")
    lines.append("")
    lines.append("So exactly one of the four named distributions can be reported. Rather than leave the")
    lines.append("other repository blank, the histogram for sikt is built over all of its projects and")
    lines.append("clearly labelled as metadata-only. The empty cells are a finding about these two")
    lines.append("repositories, not a gap in the pipeline.")
    _text_page(pdf, lines, title="Distributions to report about (slide 29)", size=9.6)


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------

def build_pdf(conn, out_path=OUT_PDF):
    summary = summary_by_repository(conn)
    totals = {
        "projects": conn.execute(
            "SELECT COUNT(*) FROM PROJECT_CLASSIFICATION WHERE primary_class IS NOT NULL"
        ).fetchone()[0],
        "files": conn.execute("SELECT COUNT(*) FROM FILE_CLASSIFICATION").fetchone()[0],
    }

    with PdfPages(out_path) as pdf:
        _title_page(pdf, summary, totals)
        _method_page(pdf)
        _distribution_page(pdf, summary)

        for rid, s in sorted(summary.items()):
            classes = s["classes"]
            classified = sum(n for _, n in classes)
            _histogram_page(pdf, s["name"], rid, classes)
            _table_page(pdf, s["name"], rid, classes, classified)
            _comments_page(pdf, rid, s, _comments_for(rid, s, conn))

        d = pdf.infodict()
        d["Title"] = f"QDArchive Seeding Part 2 - Classification Results ({STUDENT_ID})"
        d["Author"] = STUDENT_ID
        d["Subject"] = "ISIC Rev. 5 classification of seeded qualitative research projects"

    print(f"[PDF] -> {os.path.basename(out_path)}")
    return out_path
