"""
scrapers/ihsn_scraper.py
Scrapes qualitative research projects from IHSN using the public NADA REST API,
then downloads all publicly available files for each project.

IHSN catalog : https://catalog.ihsn.org
API base     : https://catalog.ihsn.org/index.php/api/

HOW DOWNLOADS WORK (discovered by inspecting real project pages):
  Every project has a /related-materials page with direct download links:
    https://catalog.ihsn.org/catalog/{id}/related-materials
  Links follow the pattern:
    https://catalog.ihsn.org/catalog/{id}/download/{file_id}
  
  Additionally, two metadata files are always publicly available:
    DDI/XML : https://catalog.ihsn.org/metadata/export/{id}/ddi
    JSON    : https://catalog.ihsn.org/metadata/export/{id}/json

  These are ALL downloadable without login.
  The actual microdata files need registration (FAILED_LOGIN_REQUIRED).

download_method = API-CALL
Repo folder    = ihsn
Project folder = <numeric NADA catalog id>

Student: 23135689
"""

import os
import sys
import time
import re
import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db.database import (
    insert_project, insert_file, insert_keyword,
    insert_person, insert_license, project_exists,
)
from pipeline.downloader import download_file

# ── constants ──────────────────────────────────────────────────────────────
REPO_ID   = 1
REPO_NAME = "ihsn"
REPO_URL  = "https://catalog.ihsn.org"
API_BASE  = "https://catalog.ihsn.org/index.php/api"

QUERIES = [
    "qualitative",
    "interview",
    "focus group",
    "qdpx",
    "qualitative data",
]

PAGE_SIZE     = 50
REQUEST_DELAY = 1.0
MAX_PROJECTS  = 300

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; QDArchive-Seeder/1.0; "
        "FAU-Student-23135689; +https://oss.cs.fau.de)"
    )
}

DATA_ROOT = os.path.join(os.path.dirname(__file__), "..", "data")


# ── helpers ────────────────────────────────────────────────────────────────
def _get(session, url, params=None, retries=3):
    for attempt in range(retries):
        try:
            resp = session.get(url, params=params, headers=HEADERS, timeout=30)
            if resp.status_code == 200:
                return resp
            if resp.status_code == 429:
                time.sleep(10)
                continue
        except requests.RequestException:
            time.sleep(REQUEST_DELAY * (attempt + 1))
    return None


def _normalize_license(raw):
    if not raw:
        return raw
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
        "odbl":          "ODbL",
        "odc-by":        "ODC-By",
        "pddl":          "PDDL",
    }
    return mapping.get(raw.strip().lower(), raw.strip())


def _extract_license(study, form_model):
    """
    Extract license/access info from the study detail.
    IHSN API rarely has explicit CC licenses — we map form_model
    to a readable label and also search for CC patterns in text fields.
    """
    # Search nested fields for a CC/ODbL string
    candidates = [
        (study.get("dataset_info") or {}).get("access_conditions") or "",
        study.get("access_conditions") or "",
        study.get("license") or "",
        study.get("data_access") or "",
    ]
    cc_pattern = re.compile(
        r"(CC[\s\-]?(BY|0|BY[\s\-]SA|BY[\s\-]NC|BY[\s\-]ND|BY[\s\-]NC[\s\-]ND)"
        r"[\s\-]?(\d+\.\d+)?|ODbL|PDDL|ODC[\s\-]By|public domain)",
        re.IGNORECASE
    )
    for c in candidates:
        if c:
            m = cc_pattern.search(c)
            if m:
                return _normalize_license(m.group(0))

    # Map form_model to readable label
    model_map = {
        "direct":   "Open Access",
        "remote":   "Access: remote repository",
        "licensed": "Licensed access",
        "enclave":  "Enclave access",
        "na":       "Not accessible",
        "other":    "Other access",
    }
    if form_model:
        return model_map.get(form_model.lower(), f"Access: {form_model}")
    return None


def _download_project_files(session, nada_id, project_id, dest_dir):
    """
    Download all publicly available files for a project:

    1. JSON metadata  — always public, no login needed
    2. DDI/XML        — always public, no login needed
    3. Related materials (questionnaires, reports, technical docs)
       scraped from /catalog/{id}/related-materials page
       Links follow pattern: /catalog/{id}/download/{file_id}
    4. Try /resources API as fallback
    """
    downloaded = 0

    # ── 1. JSON metadata (always public) ────────────────────────────────
    json_url  = f"{REPO_URL}/metadata/export/{nada_id}/json"
    json_path = os.path.join(dest_dir, f"{nada_id}_metadata.json")
    result    = download_file(json_url, json_path, session=session)
    insert_file(project_id, result["file_name"], "json", result["status"])
    print(f"    [FILE] {result['status']:30s}  {result['file_name']}")
    if result["status"] == "SUCCEEDED":
        downloaded += 1
    time.sleep(REQUEST_DELAY)

    # ── 2. DDI/XML metadata (always public) ─────────────────────────────
    ddi_url  = f"{REPO_URL}/metadata/export/{nada_id}/ddi"
    ddi_path = os.path.join(dest_dir, f"{nada_id}_metadata.xml")
    result   = download_file(ddi_url, ddi_path, session=session)
    insert_file(project_id, result["file_name"], "xml", result["status"])
    print(f"    [FILE] {result['status']:30s}  {result['file_name']}")
    if result["status"] == "SUCCEEDED":
        downloaded += 1
    time.sleep(REQUEST_DELAY)

    # ── 3. Related materials page ─────────────────────────────────────────
    materials_url = f"{REPO_URL}/catalog/{nada_id}/related-materials"
    resp = None
    try:
        resp = session.get(materials_url, headers=HEADERS, timeout=20)
    except requests.RequestException:
        pass

    if resp and resp.status_code == 200:
        soup = BeautifulSoup(resp.text, "html.parser")

        # Find all download links matching the IHSN pattern:
        # href="/catalog/{id}/download/{file_id}"  or full URL
        download_pattern = re.compile(
            r"(/catalog/\d+/download/\d+|catalog\.ihsn\.org/catalog/\d+/download/\d+)",
            re.IGNORECASE
        )
        seen_hrefs = set()
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if not download_pattern.search(href):
                continue
            if href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            # Build absolute URL
            if href.startswith("http"):
                file_url = href
            elif href.startswith("/"):
                file_url = f"{REPO_URL}{href}"
            else:
                file_url = f"{REPO_URL}/{href}"

            # Get filename from link text or title attribute
            link_text  = link.get_text(strip=True)
            link_title = link.get("title") or ""
            # Prefer title attribute (has actual filename) or text
            raw_name   = link_title or link_text or f"file_{downloaded}"
            # Sanitize filename
            safe_name  = re.sub(r'[<>:"/\\|?*]', "_", raw_name)[:100]
            # Determine extension from title or URL
            ext = os.path.splitext(link_title)[1] or os.path.splitext(href)[1] or ".bin"
            if not safe_name.endswith(ext):
                safe_name = safe_name + ext

            dest_path = os.path.join(dest_dir, safe_name)
            result    = download_file(file_url, dest_path, session=session)
            insert_file(
                project_id,
                result["file_name"],
                result["file_type"],
                result["status"]
            )
            print(f"    [FILE] {result['status']:30s}  {safe_name}")
            if result["status"] == "SUCCEEDED":
                downloaded += 1
            time.sleep(REQUEST_DELAY)

    elif resp and resp.status_code in (401, 403):
        insert_file(project_id, "related_materials", "html", "FAILED_LOGIN_REQUIRED")
    elif resp:
        insert_file(project_id, "related_materials", "html", "FAILED_SERVER_UNRESPONSIVE")

    # ── 4. /resources API fallback ───────────────────────────────────────
    time.sleep(REQUEST_DELAY)
    res_resp = _get(session, f"{API_BASE}/catalog/{nada_id}/resources")
    if res_resp:
        try:
            resources = res_resp.json()
            if isinstance(resources, dict):
                resources = resources.get("resources", [])
            for resource in (resources or []):
                file_url = (
                    resource.get("url")
                    or resource.get("download_url")
                    or ""
                )
                if not file_url or not file_url.startswith("http"):
                    continue
                fname     = (
                    resource.get("title")
                    or os.path.basename(file_url.split("?")[0])
                    or "resource_file"
                )
                safe_name = re.sub(r'[<>:"/\\|?*]', "_", fname)[:100]
                dest_path = os.path.join(dest_dir, safe_name)
                # Skip if already downloaded
                if os.path.exists(dest_path):
                    continue
                result = download_file(file_url, dest_path, session=session)
                insert_file(
                    project_id,
                    result["file_name"],
                    result["file_type"],
                    result["status"]
                )
                print(f"    [FILE] {result['status']:30s}  {safe_name}")
                if result["status"] == "SUCCEEDED":
                    downloaded += 1
                time.sleep(REQUEST_DELAY)
        except Exception:
            pass

    # ── 5. Try to get microdata (will be login-required for most) ────────
    microdata_url = f"{REPO_URL}/catalog/{nada_id}/get-microdata"
    try:
        r = session.get(microdata_url, headers=HEADERS, timeout=15)
        if r.status_code in (401, 403):
            insert_file(project_id, "microdata", "sav", "FAILED_LOGIN_REQUIRED")
        elif r.status_code == 200:
            # Check if there's actually a download on this page
            soup2 = BeautifulSoup(r.text, "html.parser")
            has_download = any(
                "download" in a.get("href", "").lower()
                for a in soup2.find_all("a", href=True)
            )
            if not has_download:
                insert_file(project_id, "microdata", "sav", "FAILED_LOGIN_REQUIRED")
    except requests.RequestException:
        pass

    print(f"    [IHSN] Project {nada_id}: {downloaded} file(s) downloaded.")
    return downloaded


# ── main entry ────────────────────────────────────────────────────────────
def scrape_ihsn(max_projects=MAX_PROJECTS, data_root=DATA_ROOT):
    session = requests.Session()
    seen_ids       = set()
    total_inserted = 0

    for query in QUERIES:
        print(f"\n[IHSN] Query: '{query}'")
        page = 1

        while True:
            params = {
                "ps": PAGE_SIZE, "page": page,
                "format": "json", "sk": query,
            }
            resp = _get(session, f"{API_BASE}/catalog/search", params=params)
            if resp is None:
                print(f"  [IHSN] No response on page {page}, skipping.")
                break

            data = resp.json()
            rows = data.get("result", {}).get("rows", [])
            if not rows:
                break

            for row in rows:
                if total_inserted >= max_projects:
                    print(f"[IHSN] Cap ({max_projects}) reached, stopping.")
                    return

                nada_id    = row.get("id")
                form_model = row.get("form_model") or ""
                project_url = row.get("url") or f"{REPO_URL}/catalog/{nada_id}"

                if nada_id in seen_ids or project_exists(project_url):
                    seen_ids.add(nada_id)
                    continue
                seen_ids.add(nada_id)

                # ── full detail via API ──────────────────────────────────
                time.sleep(REQUEST_DELAY)
                detail_resp = _get(session, f"{API_BASE}/catalog/{nada_id}")
                detail = detail_resp.json() if detail_resp else {}
                study  = detail.get("dataset", detail)

                title       = (study.get("title") or row.get("title", "")).strip()
                description = (study.get("description") or "").strip()
                language    = study.get("language") or None
                doi         = study.get("doi") or None
                upload_date = (
                    study.get("upload_date")
                    or study.get("year_start")
                    or row.get("created")
                )
                version = study.get("version") or None

                authoring_entity = (
                    study.get("authoring_entity")
                    or row.get("authoring_entity")
                    or ""
                )

                license_str = _extract_license(study, form_model)

                kw_raw = study.get("keywords") or []
                if isinstance(kw_raw, str):
                    kw_raw = [k.strip() for k in kw_raw.split(",")]

                # ── create disk folder ───────────────────────────────────
                project_folder = str(nada_id)
                dest_dir = os.path.join(data_root, REPO_NAME, project_folder)
                os.makedirs(dest_dir, exist_ok=True)

                # ── insert project into DB ───────────────────────────────
                project_id = insert_project(
                    query_string               = query,
                    repository_id              = REPO_ID,
                    repository_url             = REPO_URL,
                    project_url                = project_url,
                    title                      = title or f"IHSN Project {nada_id}",
                    description                = description,
                    language                   = language,
                    doi                        = doi,
                    upload_date                = str(upload_date) if upload_date else None,
                    version                    = version,
                    download_repository_folder = REPO_NAME,
                    download_project_folder    = project_folder,
                    download_version_folder    = None,
                    download_method            = "API-CALL",
                )
                total_inserted += 1
                print(f"  [IHSN] Inserted project {project_id}: {title[:60]}")

                for kw in kw_raw:
                    if kw:
                        insert_keyword(project_id, kw)
                insert_keyword(project_id, f"query:{query}")

                if authoring_entity:
                    for name in authoring_entity.split(";"):
                        name = name.strip()
                        if name:
                            insert_person(project_id, name, role="AUTHOR")

                if license_str:
                    insert_license(project_id, license_str)

                # ── download files ───────────────────────────────────────
                time.sleep(REQUEST_DELAY)
                _download_project_files(session, nada_id, project_id, dest_dir)

            total_found = data.get("result", {}).get("found", 0)
            if page * PAGE_SIZE >= total_found:
                break
            page += 1
            time.sleep(REQUEST_DELAY)

    print(f"\n[IHSN] Done. Total projects inserted: {total_inserted}")