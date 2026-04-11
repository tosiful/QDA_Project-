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
│   ├── ihsn_scraper.py        ← IHSN via NADA REST API (API-CALL)
│   └── sikt_scraper.py        ← Sikt via CESSDA OAI-PMH (SCRAPING)
│
├── export/
│   └── export_csv.py          ← Export all tables to CSV
│
└── scripts/
    └── retry_failed.py        ← Retry FAILED_SERVER_UNRESPONSIVE downloads
```

> **Note:** `data/` and `export_csv/` are in `.gitignore`.
> The `data/` folder is uploaded separately to FAUbox/Google Drive.

---

## Database Schema

### REPOSITORIES
| Column | Type | Required |
|--------|------|----------|
| id | INTEGER PK | ✓ |
| name | TEXT | ✓ |
| url | TEXT | ✓ |

### PROJECTS
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| query_string | TEXT | Search query that found this project |
| repository_id | INTEGER FK | → REPOSITORIES |
| repository_url | TEXT | Top-level repo URL |
| project_url | TEXT | Full project page URL |
| version | TEXT | Version string if any |
| title | TEXT | Project title |
| description | TEXT | Abstract |
| language | TEXT | BCP 47 e.g. `en`, `no` |
| doi | TEXT | Full DOI URL |
| upload_date | TEXT | Upload/publication date |
| download_date | TEXT | Timestamp of our download |
| download_repository_folder | TEXT | e.g. `ihsn` or `sikt` |
| download_project_folder | TEXT | e.g. `13286` or `NSD3314` |
| download_version_folder | TEXT | Optional version subfolder |
| download_method | TEXT | `API-CALL` or `SCRAPING` |

### FILES
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| project_id | INTEGER FK | → PROJECTS |
| file_name | TEXT | Filename on disk |
| file_type | TEXT | Lowercase extension, no dot |
| status | TEXT | `SUCCEEDED` / `FAILED_SERVER_UNRESPONSIVE` / `FAILED_LOGIN_REQUIRED` / `FAILED_TOO_LARGE` |

### KEYWORDS
| Column | Type |
|--------|------|
| id | INTEGER PK |
| project_id | INTEGER FK |
| keyword | TEXT |

### PERSON_ROLE
| Column | Type | Notes |
|--------|------|-------|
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

## Setup and Usage

### 1. Clone the repository
```bash
git clone https://github.com/tosiful/QDA_Project-
cd QDA_Project-
```

### 2. Install dependencies (no virtual env needed if Python is on PATH)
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
python main.py --stats      # Print row counts
python main.py --export     # Export all tables to export_csv/
python scripts/retry_failed.py   # Retry failed downloads
```

---

## Download Methods

| Repository | Method | Reason |
|-----------|--------|--------|
| IHSN | `API-CALL` | IHSN runs a public NADA REST API at `catalog.ihsn.org/index.php/api/` |
| Sikt | `SCRAPING` | Surveybanken is a JS SPA with no public API; we harvest via the CESSDA OAI-PMH endpoint at `datacatalogue.cessda.eu/oai-pmh/v0/oai` and scrape NSD pages for files |

---

## Technical Challenges (Data – Not Programming)

> Reported as required by Prof. Riehle.

### 1. IHSN Catalog Is Dominated by Quantitative Microdata, Not QDA Files
The IHSN catalog contains 12,826 projects, the vast majority being large-scale quantitative household surveys (censuses, LSMS, enterprise surveys). Keyword searches for "qualitative" and "interview" match projects that *mention* qualitative methods in their descriptions but contain only SPSS `.sav` files, PDF questionnaires, or restricted microdata — not QDA analysis files (`.qdpx`, `.nvp`, etc.). This is a fundamental mismatch between IHSN's primary content type and QDArchive's target data.

### 2. IHSN Files Are Almost Entirely Login-Restricted
Even when metadata is publicly accessible via the NADA API, the actual data files for the vast majority of IHSN projects are published under a "Licensed" or "Enclave" access model. They require account registration, a formal data request, and approval. This means `FILES.status` is systematically `FAILED_LOGIN_REQUIRED` for most projects. The public API exposes rich metadata but not the raw files.

### 3. Sikt (Surveybanken) Has No Public Bulk Search API
Sikt's Surveybanken is a React SPA; all visible browser API calls use internal session-token-protected endpoints. There is no documented public REST search API. We work around this by harvesting the **CESSDA Data Catalogue OAI-PMH endpoint** (`datacatalogue.cessda.eu/oai-pmh/v0/oai`), which aggregates Sikt/NSD metadata among other European archives. However, CESSDA records all 40,000+ entries from multiple archives with no NSD-specific filter parameter, so we must harvest everything and filter by `dc:publisher` for "NSD"/"Sikt".

### 4. Sikt Datasets Require Formal Ordering (Not Free Download)
Like IHSN, most Sikt/NSD datasets require a formal order through the Sikt web interface. A user account and data usage agreement are required. Only a small subset is marked as open/freely downloadable. Files for restricted datasets are recorded as `FAILED_LOGIN_REQUIRED`.

### 5. Inconsistent and Raw Keyword Strings
Keywords are stored as-is (professor's primary rule: do not change data during acquisition). Significant inconsistency exists:
- Comma-separated strings treated as single keywords (e.g. `"interlanguage pragmatics, EFL learners, scoping review"`)
- Mixed capitalisation (`EFL Learners` vs `efl-learners`)
- Norwegian-language keywords in Sikt records mixed with English
These will be normalised in Part 2 classification.

### 6. License Field Often Missing or Free-Text in IHSN
Many IHSN projects do not include a structured license field. Access conditions appear as free text like `"Licensed files are accessible only to registered users"`, which does not map to any CC/ODbL short form. These are stored as-is. The `form_model` field (`licensed`, `remote`, `direct`) provides some signal but is not a license.

### 7. Duplicate IHSN Projects Across Multiple Versions
IHSN projects often appear multiple times with different version suffixes in the IDNO string (e.g. `v01_M`, `v7.5_A_IPUMS`). Each version has its own numeric catalog ID and is treated as a separate project row. Deduplication across versions is a Part 2 task.

---

## Data Folder (Not on GitHub)

The `data/` folder is excluded from Git (see `.gitignore`) and uploaded to:

> **FAUbox / Google Drive link:** *(to be filled in after upload)*

Structure:
```
data/
  ihsn/
    {nada_id}/
      file.pdf
      file.sav
      ...
  sikt/
    NSD{id}/
      restricted_data   (or downloaded files if open)
      ...
```

---

## Submission Checklist

- [x] `23135689-seeding.db` committed to repo root
- [x] All 6 tables with correct schema and enum CHECK constraints
- [x] `download_method` = `API-CALL` (IHSN) or `SCRAPING` (Sikt)
- [x] `download_repository_folder` and `download_project_folder` populated
- [x] `FILES.status` uses only the 4 allowed enum values
- [x] `PERSON_ROLE.role` uses only the 5 allowed enum values
- [x] Keywords stored as-is (no normalisation during acquisition)
- [x] Licenses stored as-is or mapped to short form where unambiguous
- [x] README with Technical Challenges section
- [x] Git tag `part-1-release` created
- [ ] `data/` folder uploaded to FAUbox/Google Drive
- [ ] Submission form filled with GitHub link + data folder link

---

## Git Tag

```bash
git tag part-1-release
git push origin main --tags
```

---

## Contact

Student: 23135689  
Course forum: https://myc.uni1.de/course/view.php?id=23  
Professor: dirk.riehle@fau.de
