"""
classification/text_extract.py
Extract text from the downloaded files (the "base data").
Student: 23135689

Part 2 Step 2 requires the classifier to use "both the base data (the files)
and the metadata". This module supplies the base-data half: it walks the
project folder under data/ and pulls readable text out of the files that have
any.

Practical constraints, and how they are handled:

  * The archive is ~1.9 GB over 1885 files. Re-extracting on every run would
    make the pipeline unusable, so extracted text is cached under .cache/text/
    keyed by path + size + mtime. The cache is gitignored.

  * PDFs dominate (1062 of them) and some are 200+ page statistical yearbooks.
    Only the first MAX_PAGES pages are read: the title page, abstract and
    introduction carry the topical signal, while later pages are data tables
    that add noise and cost. MAX_CHARS caps the per-file budget.

  * .sav/.dta/.zip and other binary formats are skipped - their extensions
    already feed PROJECT_TYPE, and their contents are not readable text.
"""

import hashlib
import json
import os
import re

MAX_PAGES = 12
MAX_CHARS = 60_000

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA_DIR = os.path.join(ROOT, "data")
CACHE_DIR = os.path.join(ROOT, ".cache", "text")

TEXT_EXTENSIONS = {"txt", "md", "csv", "json", "xml", "htm", "html"}
PDF_EXTENSIONS = {"pdf"}

_ws = re.compile(r"\s+")


def _cache_key(path):
    try:
        st = os.stat(path)
        raw = f"{path}|{st.st_size}|{int(st.st_mtime)}"
    except OSError:
        raw = path
    return hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()


def _cache_get(path):
    fp = os.path.join(CACHE_DIR, _cache_key(path) + ".json")
    if os.path.exists(fp):
        try:
            with open(fp, encoding="utf-8") as fh:
                return json.load(fh).get("text", "")
        except (OSError, ValueError):
            return None
    return None


def _cache_put(path, text):
    os.makedirs(CACHE_DIR, exist_ok=True)
    fp = os.path.join(CACHE_DIR, _cache_key(path) + ".json")
    try:
        with open(fp, "w", encoding="utf-8") as fh:
            json.dump({"path": path, "text": text}, fh)
    except OSError:
        pass


def _clean(text):
    return _ws.sub(" ", text or "").strip()[:MAX_CHARS]


def _extract_pdf(path):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError:
        return ""
    try:
        reader = PdfReader(path)
        pages = reader.pages[:MAX_PAGES]
        return _clean(" ".join((p.extract_text() or "") for p in pages))
    except Exception:
        # Malformed PDFs are common in this archive (see README technical
        # challenges). A file we cannot parse simply contributes no base-data
        # text; the metadata still classifies the project.
        return ""


def _extract_plain(path):
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            with open(path, encoding=enc) as fh:
                return _clean(fh.read(MAX_CHARS * 2))
        except (UnicodeDecodeError, OSError):
            continue
    return ""


def _extract_docx(path):
    try:
        import zipfile
        from xml.etree import ElementTree
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml")
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        root = ElementTree.fromstring(xml)
        return _clean(" ".join(n.text or "" for n in root.iter(ns + "t")))
    except Exception:
        return ""


def _extract_xlsx(path):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        chunks = []
        for ws in wb.worksheets[:5]:
            chunks.append(str(ws.title))
            for i, row in enumerate(ws.iter_rows(max_row=200, values_only=True)):
                if i > 200:
                    break
                chunks.extend(str(c) for c in row if isinstance(c, str))
        wb.close()
        return _clean(" ".join(chunks))
    except Exception:
        return ""


def extract_file_text(path):
    """Return readable text for one file, using the cache when possible."""
    cached = _cache_get(path)
    if cached is not None:
        return cached

    ext = os.path.splitext(path)[1].lower().lstrip(".")
    if ext in PDF_EXTENSIONS:
        text = _extract_pdf(path)
    elif ext in TEXT_EXTENSIONS:
        text = _extract_plain(path)
    elif ext == "docx":
        text = _extract_docx(path)
    elif ext in ("xlsx", "xlsm"):
        text = _extract_xlsx(path)
    else:
        text = ""

    _cache_put(path, text)
    return text


def project_folder(repo_folder, project_folder_name):
    return os.path.join(DATA_DIR, repo_folder or "", project_folder_name or "")


def extract_project_text(repo_folder, project_folder_name, per_file=False):
    """
    Extract base-data text for one project.

    per_file=False -> a single concatenated string for the project.
    per_file=True  -> dict of {file_name: text} so each primary data file can be
                      classified on its own (Part 2 Step 3).
    """
    folder = project_folder(repo_folder, project_folder_name)
    if not os.path.isdir(folder):
        return {} if per_file else ""

    out = {}
    for entry in sorted(os.listdir(folder)):
        fp = os.path.join(folder, entry)
        if not os.path.isfile(fp):
            continue
        text = extract_file_text(fp)
        if text:
            out[entry] = text

    if per_file:
        return out
    return _clean(" ".join(out.values()))
