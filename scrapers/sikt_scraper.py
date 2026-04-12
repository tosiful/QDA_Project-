"""
scrapers/sikt_scraper.py
Harvests Sikt/NSD research datasets using the DataCite public REST API.

WHY DATACITE AND NOT CESSDA OAI-PMH:
  The CESSDA OAI-PMH catalogue (40,000+ records) does contain Sikt data,
  but their records use SHA-256 hashed UUIDs as identifiers — there is
  NO field containing "NSD", "sikt", or "10.18712" that can be filtered on.
  After scanning all 45,500 records twice, zero NSD records were matched.

  The correct approach is the DataCite public REST API:
    https://api.datacite.org/dois?prefix=10.18712
  Sikt/NSD registers ALL their datasets under DOI prefix 10.18712.
  This API is fully public, no authentication required, and returns
  structured JSON metadata including title, description, creators,
  subjects (keywords), rights (license), dates, and related identifiers.

  This is "API-CALL" access to a documented public endpoint.

download_method = API-CALL   (DataCite public REST API, documented)
Repo folder    = sikt
Project folder = NSD{id}  derived from the DOI suffix

Example DOI: 10.18712/NSD-NSD3314-V1  → folder NSD3314

Student: 23135689
"""

import os
import sys
import time
import re
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db.database import (
    insert_project, insert_file, insert_keyword,
    insert_person, insert_license, project_exists,
)
from pipeline.downloader import download_file

# ── constants ──────────────────────────────────────────────────────────────
REPO_ID   = 2
REPO_NAME = "sikt"
REPO_URL  = "https://sikt.no/en/find-data"

# DataCite public REST API — no auth needed for reading
DATACITE_API  = "https://api.datacite.org/dois"
NSD_PREFIX    = "10.18712"          # Sikt/NSD's registered DOI prefix
PAGE_SIZE     = 25                  # DataCite default; max 1000
REQUEST_DELAY = 1.0
MAX_PROJECTS  = 200

DATA_ROOT = os.path.join(os.path.dirname(__file__), "..", "data")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; QDArchive-Seeder/1.0; "
        "FAU-Student-23135689; +https://oss.cs.fau.de)"
    ),
    "Accept": "application/vnd.api+json",
}

DOWNLOADABLE_EXTS = {
    ".qdpx", ".nvp", ".mx24", ".mqda", ".f4p",
    ".pdf", ".docx", ".doc", ".txt", ".xlsx",
    ".csv", ".zip", ".sav", ".dta", ".rtf", ".odt",
    ".xml", ".json",
}

QUALITATIVE_KEYWORDS = {
    "qualitative", "interview", "focus group", "ethnograph",
    "observation", "narrative", "qdpx", "grounded theory",
    "thematic analysis", "discourse analysis", "content analysis",
    "case study", "phenomenolog", "kvalitativ",
}


# ── helpers ────────────────────────────────────────────────────────────────
def _get(session, url, params=None, retries=3):
    """HTTP GET with retry."""
    for attempt in range(retries):
        try:
            resp = session.get(url, params=params, headers=HEADERS, timeout=30)
            if resp.status_code == 200:
                return resp
            if resp.status_code == 429:
                print("  [SIKT] Rate limited — waiting 30s...")
                time.sleep(30)
                continue
            print(f"  [SIKT] HTTP {resp.status_code} for {url}")
        except requests.RequestException as e:
            print(f"  [SIKT] Request error attempt {attempt+1}: {e}")
            time.sleep(REQUEST_DELAY * (attempt + 1))
    return None


def _normalize_license(raw):
    if not raw:
        return None
    mapping = {
        "cc0":           "CC0",
        "cc-zero":       "CC0",
        "public domain": "CC0",
        "cc by":         "CC BY",
        "cc-by":         "CC BY",
        "cc by 4.0":     "CC BY 4.0",
        "cc-by-4.0":     "CC BY 4.0",
        "cc by-sa":      "CC BY-SA",
        "cc-by-sa":      "CC BY-SA",
        "cc by-nc":      "CC BY-NC",
        "cc-by-nc":      "CC BY-NC",
        "cc by-nd":      "CC BY-ND",
        "cc-by-nd":      "CC BY-ND",
        "cc by-nc-nd":   "CC BY-NC-ND",
        "cc-by-nc-nd":   "CC BY-NC-ND",
    }
    lower = raw.strip().lower()
    # Try exact match first
    if lower in mapping:
        return mapping[lower]
    # Try to find a CC pattern inside the string
    for key, val in mapping.items():
        if key in lower:
            return val
    return raw.strip()


def _extract_nsd_id(doi_str):
    """
    Pull numeric NSD id from DOI suffix.
    e.g.  10.18712/NSD-NSD3314-V1  →  3314
          10.18712/NSD-NSD123-V2   →  123
    """
    m = re.search(r"NSD-NSD(\d+)", doi_str, re.IGNORECASE)
    if m:
        return m.group(1)
    m2 = re.search(r"NSD(\d+)", doi_str, re.IGNORECASE)
    if m2:
        return m2.group(1)
    return None


def _safe_text(obj, *keys, default=""):
    """Safely dig into nested dicts/lists."""
    val = obj
    for k in keys:
        if isinstance(val, dict):
            val = val.get(k)
        elif isinstance(val, list) and isinstance(k, int):
            val = val[k] if k < len(val) else None
        else:
            return default
        if val is None:
            return default
    return str(val).strip() if val is not None else default


def _extract_metadata(attrs):
    """
    Parse DataCite JSON:API attributes into flat values we need.
    DataCite schema fields reference:
      https://support.datacite.org/docs/datacite-metadata-schema
    """
    # Title
    titles = attrs.get("titles") or []
    title = next(
        (t.get("title", "") for t in titles if t.get("title")),
        ""
    ).strip()

    # Description / abstract
    descs = attrs.get("descriptions") or []
    description = " ".join(
        d.get("description", "") for d in descs
        if d.get("description")
    ).strip()

    # Language
    language = attrs.get("language") or None

    # DOI as URL
    doi_raw = attrs.get("doi") or ""
    doi_url = f"https://doi.org/{doi_raw}" if doi_raw else None

    # Landing page URL (the surveybanken page)
    landing_url = attrs.get("url") or doi_url or ""

    # Publication / upload date
    pub_year = attrs.get("publicationYear") or None
    dates_list = attrs.get("dates") or []
    upload_date = None
    for d in dates_list:
        if d.get("dateType") in ("Issued", "Created", "Submitted"):
            upload_date = d.get("date") or str(pub_year) if pub_year else None
            break
    if not upload_date and pub_year:
        upload_date = str(pub_year)

    # Creators → PERSON_ROLE
    creators_raw = attrs.get("creators") or []
    creators = []
    for c in creators_raw:
        name = c.get("name") or ""
        if name:
            creators.append(name.strip())

    # Subjects / keywords
    subjects_raw = attrs.get("subjects") or []
    keywords = []
    for s in subjects_raw:
        kw = s.get("subject") or ""
        if kw:
            keywords.append(kw.strip())

    # Rights / license
    rights_list = attrs.get("rightsList") or []
    license_str = None
    for r in rights_list:
        uri = r.get("rightsUri") or r.get("rights") or ""
        if uri:
            license_str = uri
            break
    if license_str:
        license_str = _normalize_license(license_str)

    # Related identifiers (e.g. supplementary files)
    related = attrs.get("relatedIdentifiers") or []

    return {
        "title":       title,
        "description": description,
        "language":    language,
        "doi_url":     doi_url,
        "landing_url": landing_url,
        "upload_date": upload_date,
        "creators":    creators,
        "keywords":    keywords,
        "license_str": license_str,
        "related":     related,
    }


def _try_download_files(session, nsd_id, project_id, dest_dir,
                        landing_url, related_identifiers):
    """
    Attempt to download files for a Sikt/NSD dataset.

    Strategy (in order):
    1. Try to download the DDI/XML codebook from the old NSD endpoint
       https://www.nsd.no/nsddata/serier/en/study/?studyNumber=NSD{id}
    2. Scrape that page for any downloadable links
    3. Try related identifiers from DataCite metadata
    4. Record FAILED_LOGIN_REQUIRED for actual data files (always restricted)
    """
    downloaded = 0

    # ── 1 + 2: NSD study page ────────────────────────────────────────────
    study_url = (
        f"https://www.nsd.no/nsddata/serier/en/study/"
        f"?studyNumber=NSD{nsd_id}"
    )
    resp = None
    try:
        resp = session.get(study_url, headers=HEADERS, timeout=20)
    except requests.RequestException:
        pass

    if resp and resp.status_code == 200:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")
        for link in soup.find_all("a", href=True):
            href = link["href"]
            ext  = os.path.splitext(href.split("?")[0])[1].lower()
            if ext not in DOWNLOADABLE_EXTS:
                continue
            file_url = (
                href if href.startswith("http")
                else f"https://www.nsd.no{href}"
            )
            fname    = os.path.basename(file_url.split("?")[0]) or f"file_{downloaded}"
            dest     = os.path.join(dest_dir, fname)
            result   = download_file(file_url, dest, session=session)
            insert_file(
                project_id, result["file_name"],
                result["file_type"], result["status"]
            )
            print(f"    [FILE] {result['status']:30s}  {fname}")
            if result["status"] == "SUCCEEDED":
                downloaded += 1
            time.sleep(REQUEST_DELAY)

    elif resp and resp.status_code in (401, 403):
        insert_file(project_id, "nsd_study_page", "html", "FAILED_LOGIN_REQUIRED")
    elif resp:
        insert_file(project_id, "nsd_study_page", "html", "FAILED_SERVER_UNRESPONSIVE")
    else:
        insert_file(project_id, "nsd_study_page", "html", "FAILED_SERVER_UNRESPONSIVE")

    # ── 3: Related identifiers from DataCite ────────────────────────────
    for rel in related_identifiers:
        rel_id   = rel.get("relatedIdentifier") or ""
        rel_type = rel.get("relatedIdentifierType") or ""
        if rel_type == "URL" and rel_id.startswith("http"):
            ext = os.path.splitext(rel_id.split("?")[0])[1].lower()
            if ext in DOWNLOADABLE_EXTS:
                fname     = os.path.basename(rel_id.split("?")[0]) or "related_file"
                dest_path = os.path.join(dest_dir, fname)
                result    = download_file(rel_id, dest_path, session=session)
                insert_file(
                    project_id, result["file_name"],
                    result["file_type"], result["status"]
                )
                print(f"    [FILE] {result['status']:30s}  {fname}")
                if result["status"] == "SUCCEEDED":
                    downloaded += 1
                time.sleep(REQUEST_DELAY)

    # ── 4: Main data file always requires registration ───────────────────
    # Record this explicitly so the FILES table is populated even when
    # no files could be downloaded
    if downloaded == 0:
        insert_file(project_id, "restricted_data", "unknown", "FAILED_LOGIN_REQUIRED")

    return downloaded


# ── main entry ────────────────────────────────────────────────────────────
def scrape_sikt(max_projects=MAX_PROJECTS, data_root=DATA_ROOT):
    """
    Use DataCite REST API to retrieve all DOIs with prefix 10.18712 (Sikt/NSD).
    Insert metadata into the DB and attempt file downloads.
    """
    session        = requests.Session()
    seen_dois      = set()
    total_inserted = 0
    page           = 1

    print(f"  [SIKT] Using DataCite REST API, prefix={NSD_PREFIX}")
    print(f"  [SIKT] URL: {DATACITE_API}?prefix={NSD_PREFIX}&page[size]={PAGE_SIZE}")

    while total_inserted < max_projects:
        params = {
            "prefix":       NSD_PREFIX,
            "page[size]":   PAGE_SIZE,
            "page[number]": page,
            "sort":         "-created",    # newest first
        }
        resp = _get(session, DATACITE_API, params=params)
        if resp is None:
            print(f"  [SIKT] No response on page {page}. Stopping.")
            break

        try:
            payload = resp.json()
        except Exception as e:
            print(f"  [SIKT] JSON parse error: {e}")
            break

        items = payload.get("data") or []
        if not items:
            print(f"  [SIKT] No items on page {page}. Harvest complete.")
            break

        total_count = (payload.get("meta") or {}).get("total", "?")
        print(
            f"  [SIKT/DataCite] Page {page} — "
            f"{len(items)} records (total in API: {total_count})"
        )

        for item in items:
            if total_inserted >= max_projects:
                print(f"[SIKT] Cap ({max_projects}) reached. Stopping.")
                return

            attrs   = item.get("attributes") or {}
            doi_raw = attrs.get("doi") or item.get("id") or ""

            if not doi_raw or doi_raw in seen_dois:
                continue
            seen_dois.add(doi_raw)

            meta = _extract_metadata(attrs)

            # Use landing URL as project_url; fall back to doi.org URL
            project_url = meta["landing_url"] or meta["doi_url"] or ""
            if not project_url:
                continue

            if project_exists(project_url):
                continue

            nsd_id         = _extract_nsd_id(doi_raw)
            project_folder = f"NSD{nsd_id}" if nsd_id else doi_raw.replace("/", "_")
            title          = meta["title"] or f"Sikt Dataset {project_folder}"

            # Determine query_string from title/description/keywords
            combined     = " ".join(
                [title, meta["description"]] + meta["keywords"]
            ).lower()
            query_string = next(
                (kw for kw in QUALITATIVE_KEYWORDS if kw in combined),
                f"datacite:prefix:{NSD_PREFIX}",
            )

            dest_dir = os.path.join(data_root, REPO_NAME, project_folder)
            os.makedirs(dest_dir, exist_ok=True)

            project_id = insert_project(
                query_string               = query_string,
                repository_id              = REPO_ID,
                repository_url             = REPO_URL,
                project_url                = project_url,
                title                      = title,
                description                = meta["description"],
                language                   = meta["language"],
                doi                        = meta["doi_url"],
                upload_date                = meta["upload_date"],
                download_repository_folder = REPO_NAME,
                download_project_folder    = project_folder,
                download_method            = "API-CALL",
            )
            total_inserted += 1
            print(f"  [SIKT] Inserted project {project_id}: {title[:60]}")

            # Keywords
            for kw in meta["keywords"]:
                insert_keyword(project_id, kw)
            insert_keyword(project_id, f"doi:{doi_raw}")

            # People
            for name in meta["creators"]:
                insert_person(project_id, name, role="AUTHOR")

            # License
            if meta["license_str"]:
                insert_license(project_id, meta["license_str"])

            # Files
            time.sleep(REQUEST_DELAY)
            _try_download_files(
                session, nsd_id, project_id, dest_dir,
                meta["landing_url"], meta["related"]
            )

        # Check if more pages exist
        links    = payload.get("links") or {}
        next_url = links.get("next")
        if not next_url:
            print("  [SIKT/DataCite] No next page. Harvest complete.")
            break

        page += 1
        time.sleep(REQUEST_DELAY)

    print(f"\n[SIKT] Done. Total projects inserted: {total_inserted}")