"""
scrapers/ihsn_scraper.py
Scrapes qualitative research projects from IHSN using their public NADA REST API.

IHSN catalog:   https://catalog.ihsn.org
API base:       https://catalog.ihsn.org/index.php/api/

Endpoints used:
  GET /api/catalog/search?ps=50&page=1&format=json&sk=<query>  -> list projects
  GET /api/catalog/{id}                                         -> project detail
  GET /api/catalog/{id}/resources                               -> downloadable files

download_method = API-CALL   (official public REST API)
Repo folder    = ihsn
Project folder = <numeric NADA catalog id>

Student: 23135689
"""

import os
import sys
import time
import requests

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
    """HTTP GET with retry and polite back-off."""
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
    """Map common license strings to professor's preferred short forms."""
    if not raw:
        return raw
    mapping = {
        "cc0":          "CC0",
        "cc-zero":      "CC0",
        "public domain":"CC0",
        "cc by":        "CC BY",
        "cc-by":        "CC BY",
        "cc by 4.0":    "CC BY 4.0",
        "cc-by-4.0":    "CC BY 4.0",
        "cc by-sa":     "CC BY-SA",
        "cc-by-sa":     "CC BY-SA",
        "cc by-nc":     "CC BY-NC",
        "cc-by-nc":     "CC BY-NC",
        "cc by-nd":     "CC BY-ND",
        "cc-by-nd":     "CC BY-ND",
        "cc by-nc-nd":  "CC BY-NC-ND",
        "cc-by-nc-nd":  "CC BY-NC-ND",
        "odbl":         "ODbL",
        "odbl-1.0":     "ODbL-1.0",
        "odc-by":       "ODC-By",
        "odc-by-1.0":   "ODC-By-1.0",
        "pddl":         "PDDL",
    }
    return mapping.get(raw.strip().lower(), raw.strip())


# ── main entry ────────────────────────────────────────────────────────────
def scrape_ihsn(max_projects=MAX_PROJECTS, data_root=DATA_ROOT):
    """
    Iterate QUERIES, page through IHSN API results, insert metadata into
    the DB, and attempt to download all available project files.
    """
    session = requests.Session()
    seen_ids       = set()
    total_inserted = 0

    for query in QUERIES:
        print(f"\n[IHSN] Query: '{query}'")
        page = 1

        while True:
            params = {"ps": PAGE_SIZE, "page": page, "format": "json", "sk": query}
            resp = _get(session, f"{API_BASE}/catalog/search", params=params)
            if resp is None:
                print(f"  [IHSN] No response on page {page}, skipping query.")
                break

            data = resp.json()
            rows = data.get("result", {}).get("rows", [])
            if not rows:
                break

            for row in rows:
                if total_inserted >= max_projects:
                    print(f"[IHSN] Cap reached ({max_projects}), stopping.")
                    return

                nada_id     = row.get("id")
                project_url = row.get("url") or f"{REPO_URL}/catalog/{nada_id}"

                if nada_id in seen_ids or project_exists(project_url):
                    seen_ids.add(nada_id)
                    continue
                seen_ids.add(nada_id)

                # ── full detail ──────────────────────────────────────────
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
                version     = study.get("version") or None

                # authoring entity → PERSON_ROLE
                authoring_entity = (
                    study.get("authoring_entity")
                    or row.get("authoring_entity")
                    or ""
                )

                # license from multiple possible locations
                dataset_info = study.get("dataset_info") or {}
                license_raw  = (
                    dataset_info.get("access_conditions")
                    or study.get("access_conditions")
                    or study.get("license")
                    or study.get("data_access")
                    or study.get("form_model")   # e.g. "licensed", "remote"
                    or ""
                )

                # keywords
                kw_raw = study.get("keywords") or []
                if isinstance(kw_raw, str):
                    kw_raw = [k.strip() for k in kw_raw.split(",")]

                # ── disk folder ──────────────────────────────────────────
                project_folder = str(nada_id)
                dest_dir = os.path.join(data_root, REPO_NAME, project_folder)
                os.makedirs(dest_dir, exist_ok=True)

                # ── DB insert ────────────────────────────────────────────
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

                # keywords
                for kw in kw_raw:
                    if kw:
                        insert_keyword(project_id, kw)
                insert_keyword(project_id, f"query:{query}")

                # people
                if authoring_entity:
                    for name in authoring_entity.split(";"):
                        name = name.strip()
                        if name:
                            insert_person(project_id, name, role="AUTHOR")

                # license
                if license_raw:
                    insert_license(project_id, _normalize_license(license_raw))

                # ── files / resources ────────────────────────────────────
                time.sleep(REQUEST_DELAY)
                res_resp = _get(session, f"{API_BASE}/catalog/{nada_id}/resources")
                if res_resp:
                    resources = res_resp.json()
                    if isinstance(resources, dict):
                        resources = resources.get("resources", [])
                    for resource in (resources or []):
                        file_url = (
                            resource.get("url")
                            or resource.get("download_url")
                            or ""
                        )
                        if not file_url:
                            continue
                        fname     = os.path.basename(file_url.split("?")[0]) or "file"
                        dest_path = os.path.join(dest_dir, fname)
                        result    = download_file(file_url, dest_path, session=session)
                        insert_file(
                            project_id,
                            result["file_name"],
                            result["file_type"],
                            result["status"],
                        )
                        print(f"    [FILE] {result['status']:30s}  {fname}")
                        time.sleep(REQUEST_DELAY)
                else:
                    # Resources endpoint failed → record placeholder
                    insert_file(project_id, "metadata_only", "none", "FAILED_LOGIN_REQUIRED")

            total_found = data.get("result", {}).get("found", 0)
            if page * PAGE_SIZE >= total_found:
                break
            page += 1
            time.sleep(REQUEST_DELAY)

    print(f"\n[IHSN] Done. Total projects inserted: {total_inserted}")
