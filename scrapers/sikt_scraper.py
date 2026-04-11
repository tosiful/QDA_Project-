"""
scrapers/sikt_scraper.py
Harvests Sikt/NSD qualitative research projects via the CESSDA OAI-PMH endpoint.

OAI-PMH endpoint : https://datacatalogue.cessda.eu/oai-pmh/v0/oai
Metadata format  : oai_dc (Dublin Core)

Strategy:
  1. Call verb=ListRecords&metadataPrefix=oai_dc to harvest all CESSDA records.
  2. Filter records whose dc:publisher or dc:source mentions NSD / Sikt.
  3. Insert matching projects into the DB.
  4. Attempt file downloads from NSD study pages (most are login-restricted).
  5. Follow ResumptionToken for pagination through all 40 000+ records.

download_method = SCRAPING  (OAI-PMH is a standard protocol but CESSDA has
                             no public file-download API; we scrape NSD pages)
Repo folder     = sikt
Project folder  = NSD{id}  derived from dc:identifier

Student: 23135689
"""

import os
import sys
import time
import re
import requests
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db.database import (
    insert_project, insert_file, insert_keyword,
    insert_person, insert_license, project_exists,
)
from pipeline.downloader import download_file

# ── constants ──────────────────────────────────────────────────────────────
REPO_ID      = 2
REPO_NAME    = "sikt"
REPO_URL     = "https://sikt.no/en/find-data"
OAI_ENDPOINT = "https://datacatalogue.cessda.eu/oai-pmh/v0/oai"

# XML namespaces
NS = {
    "oai":    "http://www.openarchives.org/OAI/2.0/",
    "dc":     "http://purl.org/dc/elements/1.1/",
    "oai_dc": "http://www.openarchives.org/OAI/2.0/oai_dc/",
}

# Publisher/source strings that identify a record as belonging to Sikt/NSD
NSD_PUBLISHERS = {
    "nsd",
    "sikt",
    "norsk senter for forskningsdata",
    "norwegian centre for research data",
    "norwegian social science data services",
}

# Keywords that suggest qualitative content (used to set query_string in DB)
QUALITATIVE_KEYWORDS = {
    "qualitative", "interview", "focus group", "ethnograph",
    "observation", "narrative", "qdpx", "grounded theory",
    "thematic analysis", "discourse analysis", "content analysis",
    "case study", "phenomenolog", "kvalitativ",
}

REQUEST_DELAY = 1.5
MAX_PROJECTS  = 200

DATA_ROOT = os.path.join(os.path.dirname(__file__), "..", "data")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; QDArchive-Seeder/1.0; "
        "FAU-Student-23135689; +https://oss.cs.fau.de)"
    )
}


# ── helpers ────────────────────────────────────────────────────────────────
def _get_xml(session, params, retries=3):
    """Fetch OAI-PMH XML with retry."""
    for attempt in range(retries):
        try:
            resp = session.get(OAI_ENDPOINT, params=params, headers=HEADERS, timeout=60)
            if resp.status_code == 200:
                return resp.text
            if resp.status_code == 429:
                time.sleep(20)
                continue
        except requests.RequestException as e:
            print(f"    [OAI] Request error attempt {attempt + 1}: {e}")
            time.sleep(REQUEST_DELAY * (attempt + 1))
    return None


def _dc_values(metadata_el, tag):
    """Return a list of stripped text values for a Dublin Core tag."""
    return [
        e.text.strip()
        for e in metadata_el.findall(f"dc:{tag}", NS)
        if e.text and e.text.strip()
    ]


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
    return mapping.get(raw.strip().lower(), raw.strip())


def _extract_nsd_id(identifiers):
    """Pull the NSD numeric ID from identifier strings."""
    for ident in identifiers:
        m = re.search(r"NSD[-_]?(\d+)", ident, re.IGNORECASE)
        if m:
            return m.group(1)
        m2 = re.search(r"10\.18712/NSD-NSD(\d+)", ident, re.IGNORECASE)
        if m2:
            return m2.group(1)
    return None


def _is_nsd_record(publishers, sources, identifiers):
    """Return True if any field points to NSD / Sikt."""
    combined = " ".join(publishers + sources + identifiers).lower()
    return any(pub in combined for pub in NSD_PUBLISHERS)


def _try_download_nsd_files(session, nsd_id, project_id, dest_dir):
    """
    Try to download files from the NSD study page.
    Most datasets are login-restricted; we record that faithfully.
    """
    study_url = (
        f"https://www.nsd.no/nsddata/serier/en/study/"
        f"?studyNumber=NSD{nsd_id}"
    )
    try:
        resp = session.get(study_url, headers=HEADERS, timeout=20)
    except requests.RequestException:
        insert_file(project_id, "data_files", "unknown", "FAILED_SERVER_UNRESPONSIVE")
        return

    if resp.status_code in (401, 403):
        insert_file(project_id, "data_files", "unknown", "FAILED_LOGIN_REQUIRED")
        return
    if resp.status_code != 200:
        insert_file(project_id, "data_files", "unknown", "FAILED_SERVER_UNRESPONSIVE")
        return

    from bs4 import BeautifulSoup
    soup = BeautifulSoup(resp.text, "html.parser")

    DOWNLOADABLE = {
        ".qdpx", ".nvp", ".mx24", ".mqda", ".f4p",
        ".pdf", ".docx", ".doc", ".txt", ".xlsx", ".csv",
        ".zip", ".sav", ".por", ".dta", ".rtf", ".odt",
    }
    downloaded = 0
    for link in soup.find_all("a", href=True):
        href = link["href"]
        ext  = os.path.splitext(href.split("?")[0])[1].lower()
        if ext not in DOWNLOADABLE:
            continue
        file_url = href if href.startswith("http") else f"https://www.nsd.no{href}"
        fname    = os.path.basename(file_url.split("?")[0]) or f"file_{downloaded}"
        dest     = os.path.join(dest_dir, fname)
        result   = download_file(file_url, dest, session=session)
        insert_file(project_id, result["file_name"], result["file_type"], result["status"])
        print(f"    [FILE] {result['status']:30s}  {fname}")
        downloaded += 1
        time.sleep(REQUEST_DELAY)

    if downloaded == 0:
        # Page loaded but no downloadable links found → login required
        insert_file(project_id, "restricted_data", "unknown", "FAILED_LOGIN_REQUIRED")


# ── main entry ────────────────────────────────────────────────────────────
def scrape_sikt(max_projects=MAX_PROJECTS, data_root=DATA_ROOT):
    """
    Harvest CESSDA OAI-PMH, filter for NSD/Sikt records, insert into DB,
    attempt file downloads.
    """
    session        = requests.Session()
    seen_urls      = set()
    total_inserted = 0
    page_num       = 0

    # Initial OAI-PMH request
    params = {"verb": "ListRecords", "metadataPrefix": "oai_dc"}

    while total_inserted < max_projects:
        page_num += 1
        print(f"  [SIKT/OAI-PMH] Fetching page {page_num}...", flush=True)

        xml_text = _get_xml(session, params)
        if not xml_text:
            print("  [SIKT/OAI-PMH] No response – stopping.")
            break

        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as e:
            print(f"  [SIKT/OAI-PMH] XML parse error: {e}")
            break

        # OAI error element?
        error_el = root.find("oai:error", NS)
        if error_el is not None:
            print(
                f"  [SIKT/OAI-PMH] OAI error "
                f"'{error_el.attrib.get('code')}': {error_el.text}"
            )
            break

        records = root.findall(".//oai:record", NS)
        print(f"  [SIKT/OAI-PMH]   {len(records)} records on this page.")

        for record in records:
            if total_inserted >= max_projects:
                print(f"[SIKT] Cap reached ({max_projects}). Stopping.")
                return

            # Skip deleted records
            header = record.find("oai:header", NS)
            if header is not None and header.attrib.get("status") == "deleted":
                continue

            # The metadata element lives at oai_dc:dc
            metadata = record.find(
                "{http://www.openarchives.org/OAI/2.0/oai_dc/}dc"
            )
            if metadata is None:
                continue

            # Extract all Dublin Core fields
            titles       = _dc_values(metadata, "title")
            descriptions = _dc_values(metadata, "description")
            creators     = _dc_values(metadata, "creator")
            subjects     = _dc_values(metadata, "subject")
            identifiers  = _dc_values(metadata, "identifier")
            publishers   = _dc_values(metadata, "publisher")
            sources      = _dc_values(metadata, "source")
            rights_list  = _dc_values(metadata, "rights")
            dates        = _dc_values(metadata, "date")
            languages    = _dc_values(metadata, "language")

            # Only keep NSD / Sikt records
            if not _is_nsd_record(publishers, sources, identifiers):
                continue

            # Best URL: prefer DOI, otherwise first http identifier
            project_url = next(
                (i for i in identifiers if i.startswith("http")), ""
            )
            if not project_url:
                continue

            if project_url in seen_urls or project_exists(project_url):
                seen_urls.add(project_url)
                continue
            seen_urls.add(project_url)

            nsd_id         = _extract_nsd_id(identifiers)
            project_folder = f"NSD{nsd_id}" if nsd_id else f"sikt_{total_inserted}"
            title          = titles[0] if titles else f"Sikt Study {project_folder}"
            description    = " ".join(descriptions)
            language       = languages[0] if languages else None
            doi            = next((i for i in identifiers if "doi.org" in i), None)
            upload_date    = dates[0] if dates else None
            license_raw    = rights_list[0] if rights_list else None

            # Assign query_string = first matching qualitative keyword
            combined = " ".join(titles + descriptions + subjects).lower()
            query_string = next(
                (kw for kw in QUALITATIVE_KEYWORDS if kw in combined),
                "oai-pmh:NSD",
            )

            dest_dir = os.path.join(data_root, REPO_NAME, project_folder)
            os.makedirs(dest_dir, exist_ok=True)

            project_id = insert_project(
                query_string               = query_string,
                repository_id              = REPO_ID,
                repository_url             = REPO_URL,
                project_url                = project_url,
                title                      = title,
                description                = description,
                language                   = language,
                doi                        = doi,
                upload_date                = upload_date,
                download_repository_folder = REPO_NAME,
                download_project_folder    = project_folder,
                download_method            = "SCRAPING",
            )
            total_inserted += 1
            print(f"  [SIKT] Inserted project {project_id}: {title[:60]}")

            for subject in subjects:
                insert_keyword(project_id, subject)

            for creator in creators:
                insert_person(project_id, creator, role="AUTHOR")
            for publisher in publishers:
                insert_person(project_id, publisher, role="UPLOADER")

            if license_raw:
                insert_license(project_id, _normalize_license(license_raw))

            if nsd_id:
                _try_download_nsd_files(session, nsd_id, project_id, dest_dir)
            else:
                insert_file(project_id, "metadata_only", "none", "FAILED_LOGIN_REQUIRED")

        # Pagination: follow ResumptionToken
        token_el = root.find(".//oai:resumptionToken", NS)
        if token_el is None or not (token_el.text or "").strip():
            print("  [SIKT/OAI-PMH] No more pages. Harvest complete.")
            break

        params = {
            "verb":            "ListRecords",
            "resumptionToken": token_el.text.strip(),
        }
        time.sleep(REQUEST_DELAY)

    print(f"\n[SIKT] Done. Total projects inserted: {total_inserted}")
