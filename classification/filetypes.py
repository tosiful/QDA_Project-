"""
classification/filetypes.py
File-extension registry used to derive PROJECT_TYPE.
Student: 23135689

The professor's slides define three kinds of file in a qualitative research
project:

  * Slide 12 - Analysis Data files (QDA files): structured data a scientist
    creates when interpreting primary data. qdpx is the REFI standard
    (https://www.qdasoftware.org/). The slide deck points at a shared
    spreadsheet of known extensions and says "please add to it if you find new
    information", so the sets below are assembled from the REFI-QDA standard
    plus the documented native project formats of the major QDA tools.

  * Slide 13 - Primary data files: any form of qualitative data, e.g. interview
    transcripts or research articles (txt, PDF, RTF, DOCX, ...). Audio/video
    count as qualitative data too (slide 3 lists "audio/video").

  * Slide 14 - Additional data files: other files the researcher thinks belong
    to the project, which are neither analysis nor primary data. Here that is
    mainly quantitative/statistical data, tabular data and archive containers.

Anything not in any set carries no information about what the project contains
and is treated as UNKNOWN (see project_type.py).
"""

# ---------------------------------------------------------------------------
# Analysis data files (QDA files)
# ---------------------------------------------------------------------------
QDA_EXTENSIONS = {
    # REFI-QDA exchange standard - https://www.qdasoftware.org/
    "qdpx",   # REFI-QDA project
    "qdc",    # REFI-QDA codebook
    # NVivo (QSR / Lumivero)
    "nvp", "nvpx", "nvcx", "nvb",
    # MAXQDA (VERBI)
    "mx24", "mx23", "mx22", "mx21", "mx20", "mx18", "mx12", "mx11",
    "mx5", "mx4", "mx3", "mx2", "mxd",
    # ATLAS.ti
    "atlproj", "atlpack", "atl", "hpr", "hpr5", "hpr6", "hpr7", "hpr8",
    # QDA Miner / Provalis
    "ppj", "wpj",
    # Dedoose
    "dedoose",
    # Quirkos
    "qrk",
    # Transana
    "tra",
    # HyperRESEARCH
    "hs2",
    # f4analyse
    "f4a",
}

# ---------------------------------------------------------------------------
# Primary data files (qualitative data itself)
# ---------------------------------------------------------------------------
PRIMARY_TEXT_EXTENSIONS = {
    "txt", "pdf", "rtf", "doc", "docx", "odt", "md", "markdown",
    "epub", "tex", "html", "htm", "xhtml", "pages", "wpd",
}

PRIMARY_AV_EXTENSIONS = {
    # audio
    "mp3", "wav", "m4a", "aac", "flac", "ogg", "wma", "aiff", "amr",
    # video
    "mp4", "mov", "avi", "mkv", "wmv", "mpg", "mpeg", "m4v", "webm",
    # transcript / subtitle side-cars
    "srt", "vtt", "dote",
}

PRIMARY_EXTENSIONS = PRIMARY_TEXT_EXTENSIONS | PRIMARY_AV_EXTENSIONS

# ---------------------------------------------------------------------------
# Additional / other valid data files
# ---------------------------------------------------------------------------
OTHER_DATA_EXTENSIONS = {
    # statistical package data
    "sav", "por", "dta", "sas7bdat", "xpt", "rdata", "rda", "rds", "zsav",
    # statistical syntax / code
    "do", "sps", "sas", "r", "py", "ado", "jl",
    # tabular / structured
    "csv", "tsv", "xls", "xlsx", "xlsm", "ods", "json", "xml", "dat",
    "parquet", "sqlite", "db", "accdb", "mdb",
    # images (figures, scans, photo material)
    "jpg", "jpeg", "png", "tif", "tiff", "gif", "bmp", "svg", "eps",
    # archives / containers
    "zip", "rar", "7z", "tar", "gz", "tgz", "bz2",
}

# Extensions that tell us nothing. "unknown" is the literal placeholder written
# by the Part 1 pipeline when a file could not be inspected because it sits
# behind a login wall.
UNKNOWN_EXTENSIONS = {"unknown", "bin", "", None}


def normalise(ext):
    """Lowercase, strip a leading dot and surrounding whitespace."""
    if ext is None:
        return ""
    return str(ext).strip().lower().lstrip(".")


def is_qda(ext):
    return normalise(ext) in QDA_EXTENSIONS


def is_primary(ext):
    return normalise(ext) in PRIMARY_EXTENSIONS


def is_primary_text(ext):
    return normalise(ext) in PRIMARY_TEXT_EXTENSIONS


def is_other_data(ext):
    return normalise(ext) in OTHER_DATA_EXTENSIONS


def is_known(ext):
    """True if the extension carries any information about file content."""
    e = normalise(ext)
    if e in UNKNOWN_EXTENSIONS:
        return False
    return is_qda(e) or is_primary(e) or is_other_data(e)


def category(ext):
    """Return QDA / PRIMARY / OTHER / UNKNOWN for one extension."""
    e = normalise(ext)
    if is_qda(e):
        return "QDA"
    if is_primary(e):
        return "PRIMARY"
    if is_other_data(e):
        return "OTHER"
    return "UNKNOWN"
