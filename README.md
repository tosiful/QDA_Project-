# QDArchive Seeding — Part 1: Data Acquisition

| Field | Value |
|-------|-------|
| **Student ID** | 23135689 |
| **Course** | Seeding QDArchive – Applied Software Engineering Seminar/Project |
| **Professor** | Dirk Riehle, FAU Erlangen-Nürnberg |
| **Semester** | Winter 2025/26 + Summer 2026 |
| **Part 1 Deadline** | April 17, 2026 |
| **GitHub** | https://github.com/tosiful/QDA_Project- |

---

## Overview

This repository contains the **Part 1 (Data Acquisition)** pipeline for the Seeding QDArchive project.

The goal is to collect qualitative research projects — especially those containing QDA files (`.qdpx`, `.nvp`, `.mx24`, etc.) — from two assigned repositories, download all available files, and store structured metadata in a SQLite database named `23135689-seeding.db`.

### Assigned Repositories

| ID | Short name | URL |
|----|-----------|-----|
| 1  | ihsn      | https://catalog.ihsn.org |
| 2  | sikt      | https://sikt.no/en/find-data |

---

## Repository Structure

```
QDA_Project-/
│
├── 23135689-seeding.db        ← SQLite database (committed to repo root)
├── main.py                    ← Pipeline entry point
├── requirements.txt
├── .gitignore
├── README.md
│
├── db/
│   ├── schema.sql             ← 6-table schema with CHECK constraints
│   └── database.py            ← DB connection + insert helpers
│
├── pipeline/
│   └── downloader.py          ← File downloader with failure classification
│
├── scrapers/
│   ├── ihsn_scraper.py        ← IHSN via NADA REST API + HTML file scraping
│   └── sikt_scraper.py        ← Sikt via DataCite REST API (prefix 10.18712)
│
├── export/
│   └── export_csv.py          ← Export all tables to CSV
│
└── scripts/
    └── retry_failed.py        ← Retry FAILED_SERVER_UNRESPONSIVE downloads
```

> **Note:** `data/` and `export_csv/` are excluded via `.gitignore`.
> The `data/` folder is uploaded separately to FAUbox/Google Drive.

---

## Database Schema

Six tables with professor's exact enum constraints enforced via SQLite CHECK.

### REPOSITORIES
Seed table of the two assigned repositories.

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| name | TEXT | e.g. `ihsn`, `sikt` |
| url | TEXT | Top-level repository URL |

### PROJECTS
One row per qualitative research project found.

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| query_string | TEXT | Search query / keyword that found this project |
| repository_id | INTEGER FK | → REPOSITORIES |
| repository_url | TEXT | Top-level repo URL |
| project_url | TEXT | Full URL to the project's landing page |
| version | TEXT | Version string if any |
| title | TEXT | Project title |
| description | TEXT | Abstract/description |
| language | TEXT | BCP 47 language tag e.g. `en`, `no` |
| doi | TEXT | Full DOI URL e.g. `https://doi.org/10.18712/NSD-NSD3314-V1` |
| upload_date | TEXT | Date of upload/publication |
| download_date | TEXT | Timestamp of when we ran the download |
| download_repository_folder | TEXT | `ihsn` or `sikt` |
| download_project_folder | TEXT | e.g. `13286` (IHSN) or `NSD3314` (Sikt) |
| download_version_folder | TEXT | Optional version subfolder |
| download_method | TEXT | `API-CALL` or `SCRAPING` (see below) |

### FILES
One row per file per project.

| Column | Type | Allowed values |
|--------|------|----------------|
| id | INTEGER PK | |
| project_id | INTEGER FK | |
| file_name | TEXT | Filename on disk |
| file_type | TEXT | Lowercase extension without dot |
| status | TEXT | `SUCCEEDED` / `FAILED_SERVER_UNRESPONSIVE` / `FAILED_LOGIN_REQUIRED` / `FAILED_TOO_LARGE` |

### KEYWORDS
| Column | Type |
|--------|------|
| id | INTEGER PK |
| project_id | INTEGER FK |
| keyword | TEXT |

### PERSON_ROLE
| Column | Type | Allowed roles |
|--------|------|---------------|
| id | INTEGER PK | |
| project_id | INTEGER FK | |
| name | TEXT | |
| role | TEXT | `AUTHOR` / `UPLOADER` / `OWNER` / `OTHER` / `UNKNOWN` |

### LICENSES
| Column | Type |
|--------|------|
| id | INTEGER PK |
| project_id | INTEGER FK |
| license | TEXT |

---

## How Each Repository Was Scraped

### IHSN — `download_method = API-CALL`

IHSN runs a public **NADA REST API** at `https://catalog.ihsn.org/index.php/api/`.

**Step 1 — Search:** `GET /api/catalog/search?sk={query}&ps=50&page={n}&format=json`
Returns paginated list of projects matching keyword queries (`qualitative`, `interview`, `focus group`, `qdpx`, `qualitative data`).

**Step 2 — Detail:** `GET /api/catalog/{id}` returns full project metadata including title, description, language, authoring entity, access conditions.

**Step 3 — Files:** Two types of files are always publicly downloadable:
- **DDI/XML codebook:** `https://catalog.ihsn.org/metadata/export/{id}/ddi`
- **JSON metadata:** `https://catalog.ihsn.org/metadata/export/{id}/json`

Additional files (questionnaires, reports, manuals) are scraped from the project's `/related-materials` page:
- `https://catalog.ihsn.org/catalog/{id}/related-materials`
- Download links follow the pattern `/catalog/{id}/download/{file_id}`

Actual microdata files require user registration and are recorded as `FAILED_LOGIN_REQUIRED`.

**License extraction:** The IHSN API rarely includes explicit CC license strings. We search multiple nested fields (`dataset_info.access_conditions`, `access_conditions`, `license`, `data_access`) for CC/ODbL patterns using regex. The `form_model` field (`direct`, `remote`, `licensed`, `enclave`) is mapped to a readable access label as fallback.

---

### Sikt — `download_method = API-CALL`

**Why not CESSDA OAI-PMH:** The original approach was to harvest the CESSDA Data Catalogue OAI-PMH endpoint (`datacatalogue.cessda.eu/oai-pmh/v0/oai`), which aggregates data from 15+ European archives including Sikt/NSD. However, after scanning all 45,500 records across two full harvest runs, zero NSD records were matched. Investigation revealed that CESSDA OAI-PMH records use **SHA-256 hashed UUIDs** as identifiers — no field contains "NSD", "sikt.no", or "10.18712". There is no reliable filter available in the OAI-PMH Dublin Core metadata.

**Correct approach — DataCite REST API:** Sikt/NSD registers every dataset with DataCite under DOI prefix **`10.18712`**. The DataCite public REST API allows querying by prefix directly:

```
GET https://api.datacite.org/dois?prefix=10.18712&page[size]=25&page[number]={n}
```

This API is completely public (no authentication), returns structured JSON with full metadata (title, description, creators, subjects/keywords, license, publication year), and paginates via `links.next`.

**File downloads:** The actual data files require registration through Sikt's web interface. The scraper attempts to download any publicly accessible files from the old NSD study page (`www.nsd.no/nsddata/serier/en/study/?studyNumber=NSD{id}`) and from related identifiers in the DataCite metadata. Most files are correctly recorded as `FAILED_LOGIN_REQUIRED`.

---

## Setup and Usage

### 1. Clone the repository
```bash
git clone https://github.com/tosiful/QDA_Project-
cd QDA_Project-
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the full pipeline
```bash
python main.py
```

### 4. Run one scraper at a time
```bash
python main.py --ihsn-only --max-projects 300
python main.py --sikt-only --max-projects 200
```

### 5. Other commands
```bash
python main.py --stats                  # Print row counts for all tables
python main.py --export                 # Export all tables to export_csv/
python scripts/retry_failed.py          # Retry FAILED_SERVER_UNRESPONSIVE files
```

---

## Download Methods Summary

| Repository | Method | API Used |
|-----------|--------|----------|
| IHSN | `API-CALL` | NADA REST API: `catalog.ihsn.org/index.php/api/` |
| Sikt | `API-CALL` | DataCite REST API: `api.datacite.org/dois?prefix=10.18712` |

Both repositories use `API-CALL` because both are accessed via documented, public REST APIs.

---

## File Download Results

| File type | Status | Reason |
|-----------|--------|--------|
| IHSN DDI/XML codebook | `SUCCEEDED` | Always public at `/metadata/export/{id}/ddi` |
| IHSN JSON metadata | `SUCCEEDED` | Always public at `/metadata/export/{id}/json` |
| IHSN questionnaires, reports | `SUCCEEDED` (where available) | Scraped from `/related-materials` page |
| IHSN microdata (`.sav`, `.dta`) | `FAILED_LOGIN_REQUIRED` | Requires user registration |
| Sikt data files | `FAILED_LOGIN_REQUIRED` | Requires ordering through Sikt web interface |

Files larger than 500 MB are recorded as `FAILED_TOO_LARGE`.
Files causing connection errors are recorded as `FAILED_SERVER_UNRESPONSIVE`.

---

## Technical Challenges (Data — Not Programming)

> Reported as required by Prof. Riehle.

### 1. IHSN Catalog Is Dominated by Quantitative Microdata, Not QDA Files
The IHSN catalog contains 12,826 projects, almost entirely large-scale quantitative household surveys (censuses, LSMS, enterprise surveys, DHS). Keyword searches for "qualitative" and "interview" match projects that mention these methods in their descriptions but contain only SPSS `.sav` files, PDF questionnaires, or restricted microdata — not QDA analysis files (`.qdpx`, `.nvp`, `.mx24` etc.). This is a fundamental content mismatch between IHSN's primary purpose and QDArchive's target data type.

### 2. IHSN Microdata Files Are Almost Entirely Login-Restricted
Even though project metadata is fully public via the NADA API, the actual data files are published under "Licensed", "Remote", or "Enclave" access policies requiring a user account, a formal data request, and institutional approval. The NADA `/resources` API endpoint returns empty arrays for most projects. Downloadable content is limited to metadata exports (DDI/XML, JSON) and documentation files (PDF questionnaires, reports, manuals) on the `/related-materials` page.

### 3. IHSN NADA `/resources` API Returns Empty for Most Projects
The NADA REST API has a `/catalog/{id}/resources` endpoint that should list downloadable files. In practice this endpoint returns an empty list for most IHSN projects. The actual downloadable documentation files are only discoverable by scraping the HTML `/related-materials` page. This required a two-step approach: first try the API, then scrape the HTML page.

### 4. IHSN License Field Not Present in API Response
The IHSN NADA API rarely returns an explicit CC or ODbL license string. The `license` field is null for most projects. Access information is spread across `dataset_info.access_conditions`, `form_model`, and free-text fields. The `form_model` field encodes the access level as `direct`, `remote`, `licensed`, or `enclave` — which is not a license but an access type. We store a readable label derived from these fields rather than changing the original data.

### 5. Sikt: CESSDA OAI-PMH Contains No Identifiable Sikt Records
The CESSDA Data Catalogue OAI-PMH endpoint aggregates 40,000+ records from 15 European archives. Records use SHA-256 hashed internal OAI identifiers — there is no NSD-identifiable string in any Dublin Core field. Two full harvest runs (totalling 45,500+ records processed) found zero NSD records. The fix was to bypass CESSDA entirely and use the DataCite REST API by DOI prefix.

### 6. Sikt Data Files Always Require Registration/Ordering
Unlike open repositories, Sikt datasets require users to formally order data through the Sikt web interface with a user account and data usage agreement. Even publicly listed datasets are not freely downloadable. Only a small subset of special studies (like some ESS rounds) have open access. All file download attempts for Sikt are recorded as `FAILED_LOGIN_REQUIRED`.

### 7. Inconsistent Keyword Strings Across Both Repositories
Keywords are stored as-is per the professor's primary rule (do not change data during acquisition). Significant inconsistency exists: comma-separated compound strings treated as single keywords (e.g. `"interlanguage pragmatics, EFL learners, scoping review"`), mixed capitalisation, Norwegian-language keywords in Sikt records alongside English terms. Normalisation is deferred to Part 2.

### 8. Duplicate IHSN Projects Across Multiple Versions
IHSN projects often appear multiple times with different version suffixes in the IDNO string (e.g. `v01_M`, `v7.5_A_IPUMS`). Each version has its own numeric catalog ID and is stored as a separate project row. Deduplication across versions is a Part 2 task.

---

## Data Folder (Not on GitHub)

The `data/` folder is excluded from Git (see `.gitignore`) and uploaded separately.

**FAUbox / Google Drive link:** *(to be added after upload)*

Structure:
```
data/
  ihsn/
    {nada_id}/
      {nada_id}_metadata.json
      {nada_id}_metadata.xml
      Questionnaire_Part_A.pdf
      Report_2011.pdf
      ...
  sikt/
    NSD{id}/
      restricted_data       ← placeholder for login-required data
      ...
```

---

## Submission Checklist

- [x] `23135689-seeding.db` committed to repo root
- [x] All 6 tables created with correct schema and enum CHECK constraints
- [x] `FILES.status` uses only the 4 allowed enum values
- [x] `PERSON_ROLE.role` uses only the 5 allowed enum values
- [x] `download_method` is `API-CALL` for both repositories
- [x] `download_repository_folder` = `ihsn` or `sikt`
- [x] `download_project_folder` = NADA numeric ID or `NSD{id}`
- [x] LICENSES table populated (access labels + CC strings where found)
- [x] Keywords stored as-is (no normalisation during acquisition)
- [x] README with Technical Challenges section
- [x] Git tag `part-1-release` created
- [ ] `data/` folder uploaded to FAUbox / Google Drive
- [ ] Submission form filled with GitHub link + data folder link

---

## Creating the Git Tag

```bash
git add .
git commit -m "Part 1: Data acquisition complete"
git tag part-1-release
git push origin main --tags
```

---

## Contact

Student: 23135689
Course forum: https://myc.uni1.de/course/view.php?id=23
Professor: dirk.riehle@fau.de