# QDArchive Seeding — Parts 1 & 2

| Field | Value |
|-------|-------|
| **Student ID** | 23135689 |
| **Course** | Seeding QDArchive – Applied Software Engineering Seminar/Project |
| **Professor** | Dirk Riehle, FAU Erlangen-Nürnberg |
| **Semester** | Winter 2025/26 + Summer 2026 |
| **Part 1 Deadline** | April 17, 2026 |
| **Part 2 Deadline** | July 17, 2026 |
| **GitHub** | https://github.com/tosiful/QDA_Project- |

| Part | Scope | Deliverable | Tag |
|------|-------|-------------|-----|
| 1 | Data acquisition | `23135689-seeding.db` | `part-1-release` |
| 2 | Data classification | `23135689-sq26-classification.db` | `classification-results` |

> **Part 2 documentation starts at [Part 2: Data Classification](#part-2-data-classification).**

---

## Overview

This repository contains the **Part 1 (Data Acquisition)** and **Part 2 (Data Classification)** pipelines for the Seeding QDArchive project.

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
├── 23135689-seeding.db                     ← Part 1 database
├── 23135689-sq26-classification.db         ← Part 2 database  (tag: classification-results)
├── 23135689-sq26-classification.xlsx       ← Part 2 Step 4c submission table
├── 23135689-sq26-classification-report.pdf ← Part 2 Step 4d report
├── main.py                                 ← Part 1 entry point
├── main_part2.py                           ← Part 2 entry point
├── requirements.txt
├── README.md
│
├── db/
│   ├── schema.sql                ← Part 1: 6-table schema with CHECK constraints
│   ├── classification_schema.sql ← Part 2: + type column, classification tables
│   └── database.py               ← DB connection + insert helpers
│
├── pipeline/
│   └── downloader.py             ← File downloader with failure classification
│
├── scrapers/
│   ├── ihsn_scraper.py           ← IHSN via NADA REST API + HTML file scraping
│   └── sikt_scraper.py           ← Sikt via DataCite REST API (prefix 10.18712)
│
├── classification/               ← ── PART 2 ──
│   ├── isic.py                   ← ISIC Rev. 5 taxonomy loader (22 sections, 87 divisions)
│   ├── resources/
│   │   └── isic_rev5_structure.csv  ← official UNSD structure file (vendored)
│   ├── filetypes.py              ← QDA / primary / other file-extension registry
│   ├── merge.py                  ← Step 1: merge student DBs + deduplicate
│   ├── project_type.py           ← Step 1: PROJECT_TYPE cascade
│   ├── lexicon.py                ← Step 2: weighted ISIC term lexicon
│   ├── text_extract.py           ← Step 2: base-data text extraction (cached)
│   ├── classifier.py             ← Step 2: the classifier
│   ├── tags.py                   ← Step 2: search tags
│   └── run_classification.py     ← Step 3: run by project type + repository
│
├── report/                       ← ── PART 2 ──
│   ├── make_xlsx.py              ← Step 4c: XLSX table
│   └── make_pdf.py               ← Step 4d: vector-graphics PDF report
│
├── tests/
│   └── test_classification.py    ← 33 tests
│
├── export/
│   └── export_csv.py             ← Export all tables to CSV
│
└── scripts/
    └── retry_failed.py           ← Retry FAILED_SERVER_UNRESPONSIVE downloads
```

> **Note:** `data/`, `export_csv/` and `.cache/` are excluded via `.gitignore`.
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
---

# Part 2: Data Classification

Deadline **July 17, 2026**. Deliverable database: **`23135689-sq26-classification.db`**, tagged `classification-results`.

## What Part 2 Asks For, and Where It Is

| Professor's step | Requirement | Where |
|---|---|---|
| Step 1 | Merge student DBs into one, identify and remove duplicates | [`classification/merge.py`](classification/merge.py) |
| Step 1 | Filter all projects into `QDA_PROJECT` / `QD_PROJECT` / `OTHER_PROJECT` / `NOT_A_PROJECT`, add as column `type` of type `PROJECT_TYPE` | [`classification/project_type.py`](classification/project_type.py), `PROJECTS.type` |
| Step 2 | Classifier using **both** base data (files) and metadata | [`classification/classifier.py`](classification/classifier.py) |
| Step 2 | ISIC Rev. 5 taxonomy, two levels down (divisions) | [`classification/isic.py`](classification/isic.py) |
| Step 2 | Tags for searching | [`classification/tags.py`](classification/tags.py), `TAGS` table |
| Step 3 | Run per project type and per repository; classify project **and** each primary data file | [`classification/run_classification.py`](classification/run_classification.py) |
| Step 4a | Commit `student_id-sq26-classification.db`, tag `classification-results` | repo root |
| Step 4b | Report statistics by repository | `python main_part2.py --stats` |
| Step 4c | XLSX table with the 6 required columns | [`report/make_xlsx.py`](report/make_xlsx.py) |
| Step 4d | PDF report: histogram + top-20 table + comments, per repository, vector graphics | [`report/make_pdf.py`](report/make_pdf.py) |
| Ongoing | Report technical challenges with the data | [Part 2 Technical Challenges](#part-2-technical-challenges-data--not-programming) |

## Running Part 2

```bash
pip install -r requirements.txt

python main_part2.py                 # full pipeline: merge -> type -> classify -> reports
python main_part2.py --no-files      # metadata only (fast; skips PDF text extraction)
python main_part2.py --limit 50      # smoke test on the first 50 projects
python main_part2.py --stats         # print the Step 4b by-repository summary
python main_part2.py --reports-only  # rebuild XLSX + PDF from the existing DB

python -m unittest discover -s tests -v   # 33 tests
```

A full run takes roughly 50 minutes on first execution, almost entirely PDF text extraction over the 1.9 GB `data/` archive. Extracted text is cached under `.cache/` (gitignored), so re-runs take about 2 minutes.

> `data/` is **not** in the repository. Without it the pipeline still runs — the classifier falls back to metadata-only and records `classified_on = 'METADATA'`.

## Part 2 Results

### Step 1 — Merge and deduplicate

| | |
|---|---|
| Source databases merged | 1 (`23135689-seeding.db`) |
| Projects in | 500 |
| Projects kept | **495** |
| Duplicates removed | **5** |

The merger globs `*-seeding.db` in the repo root, so merging another student's database needs no code change — just drop the file in.

**Why only 5 duplicates, when 86 projects share a title?** Because deduplicating by title is wrong here, and doing it would have deleted 86 real projects:

- `Enterprise Survey 2006` appears 17 times and `European Union Statistics on Income and Living Conditions 2008-2011` 27 times. These are **separate per-country studies** with a generic shared title, each with its own NADA catalog ID.
- Sikt lists sub-studies as `NSD0639-1`, `NSD0639-3`, `NSD0639-7` — **distinct studies**, distinct DOIs.
- The genuine duplicates are same-study/different-version rows: `.../nsd-nsd3314-v1` and `.../nsd-nsd3314-v2`.

So identity is the **DOI version family** (the DOI with its trailing `-v{n}` stripped), falling back to `project_url`, then `repository + folder + title`. Within a family the highest version wins. Every dropped row is logged in the `DUPLICATES` table with the reason.

### Step 1 — PROJECT_TYPE distribution

| Repository | QDA_PROJECT | QD_PROJECT | OTHER_PROJECT | NOT_A_PROJECT | Total |
|---|---|---|---|---|---|
| 1 `ihsn` | 0 | 267 | 33 | 0 | 300 |
| 2 `sikt` | 0 | 0 | 0 | 195 | 195 |
| **Total** | **0** | **267** | **33** | **195** | **495** |

Of the four distributions the professor's slide 29 asks about, **only one is populated** (`QD_PROJECT × ihsn`). That is a finding about these two repositories, not a gap in the pipeline — see the technical challenges below.

### Step 2 — The classifier

A **weighted-lexicon scorer**, rule-based rather than LLM-based. It is deterministic, reproducible by anyone who clones the repo, needs no API key, and every decision is auditable: `PROJECT_CLASSIFICATION.evidence` names the exact terms that produced each class.

Every ISIC Rev. 5 division carries diagnostic terms ([`lexicon.py`](classification/lexicon.py), all 87 divisions covered). Each field votes, then fields combine with weights:

```
title 5  >  keywords 4  >  description 3  >  file names 2  >  file text 1
```

**Per-field normalisation is the key design decision.** Each field's votes are normalised to a distribution *before* its weight is applied, so a field contributes *"this field is 80% about education"* rather than *"this field said education 200 times"*. Without it, the classifier was measurably wrong — see technical challenge #4.

### Step 3 — What was classified

Projects are classified as the sum of their files; each **primary data file** of a `QDA_PROJECT`/`QD_PROJECT` is also classified individually, as specified. `OTHER_PROJECT` and `NOT_A_PROJECT` are classified at project level too, so that Step 4b has a class distribution to report for the Sikt repository.

| | |
|---|---|
| Projects classified | 495 (477 with a class, 18 with too little evidence) |
| Primary data files classified | 1,076 |
| Distinct ISIC divisions used | 29 of 87 |
| Projects with a secondary class | 280 |
| Mean confidence | 0.59 |
| `classified_on = METADATA+FILES` | 300 (all of IHSN — base data was used) |
| `classified_on = METADATA` | 195 (all of Sikt — no files reachable) |
| Search tags generated | 4,102 |

### Step 4b — Results by repository

**Repository 1 — `ihsn`** (300 projects, 294 classified across 20 classes). Dominant class: **85 Education** (70 projects, 23.3%).

| Rank | ISIC Rev. 5 class | Count |
|---|---|---|
| 1 | 85 Education | 70 |
| 2 | 01 Crop and animal production, hunting and related service activities | 49 |
| 3 | 86 Human health activities | 41 |
| 4 | 84 Public administration and defence; compulsory social security | 37 |
| 5 | 78 Employment activities | 30 |

**Repository 2 — `sikt`** (195 projects, all `NOT_A_PROJECT`; classified from metadata only). Dominant class: **78 Employment activities** (60 projects, 30.8%).

| Rank | ISIC Rev. 5 class | Count |
|---|---|---|
| 1 | 78 Employment activities | 60 |
| 2 | 84 Public administration and defence; compulsory social security | 30 |
| 3 | 86 Human health activities | 26 |
| 4 | 85 Education | 25 |
| 5 | 79 Travel agency, tour operator, and other travel related activities | 14 |

Both distributions are what these archives are for: IHSN is development-economics survey programmes (education, agriculture, health, public administration), and Sikt/NSD is the Norwegian national social-science archive, where the labour-force and level-of-living survey series dominate.

---

## Part 2 Database Schema

The six Part 1 tables are carried over unchanged, so the classification DB is self-contained. New and changed objects:

### PROJECTS — new columns
| Column | Type | Notes |
|---|---|---|
| `type` | TEXT | **PROJECT_TYPE enum**, `CHECK IN ('QDA_PROJECT','QD_PROJECT','OTHER_PROJECT','NOT_A_PROJECT')` |
| `source_db` | TEXT | which student DB this row was merged from |
| `source_project_id` | INTEGER | its id in that DB |

### FILES — new column
| Column | Type | Notes |
|---|---|---|
| `file_category` | TEXT | `QDA` / `PRIMARY` / `OTHER` / `UNKNOWN`, derived from `file_type` |

### PROJECT_CLASSIFICATION
One row per project: `primary_class`, `primary_class_name`, `primary_section`, `secondary_class`, `confidence`, `evidence`, and `classified_on` (`METADATA` or `METADATA+FILES`).

### FILE_CLASSIFICATION
One row per classified primary data file, same class columns.

### TAGS
`(project_id, tag, source)` — `source` ∈ `KEYWORD` / `ISIC` / `FILETYPE` / `METHOD` / `TITLE`.

### DUPLICATES
Audit trail: which row was kept, which was dropped, and why.

### SOURCE_DATABASES
Merge provenance: which DBs were merged, when, and how many projects each carried.

---

## Part 2 Technical Challenges (Data — Not Programming)

> Reported as required by Prof. Riehle. These continue the Part 1 list.

### 1. Zero QDA files exist in either repository
The headline finding. Across all 495 projects and 2,390 files there is **not one file** with a QDA extension — no `.qdpx`, `.nvp`, `.mx24`, `.atlproj`, or anything else in our registry. Consequently `QDA_PROJECT = 0` and the professor's "run the classifier once for QDA_PROJECT types" has an empty input set. This is not a scraping failure: IHSN is a catalogue of *quantitative* household and enterprise microdata (SPSS/Stata files, PDF questionnaires, DDI codebooks), and Sikt does not expose files at all without an authenticated data order. Projects whose descriptions say "qualitative" almost always mean a qualitative *component* inside a fundamentally quantitative survey, not an archived QDA analysis. **Neither assigned repository is a viable source of QDA files.**

### 2. Sikt's file types are unknowable, forcing all 195 projects to NOT_A_PROJECT
Sikt requires a formal data order through its web interface (institutional account + data usage agreement) before any file listing is visible. Part 1 could only record a placeholder row per project with `file_type = 'unknown'`. The rule is "NOT_A_PROJECT if nothing can be derived about file types", and with every file typed `unknown`, nothing can be derived. We deliberately did **not** infer file types from metadata: inventing types we never observed would produce a better-looking distribution built on fabricated evidence. The result is that Sikt — whose *metadata* is rich and topically an excellent match for QDArchive — is unseedable under its current access model. Fixing this needs an institutional agreement with Sikt, not better code.

### 3. Generic titles collide across genuinely different studies
86 IHSN projects share a title with another project (`Enterprise Survey 2006` ×17, `Investment Climate Survey 2003` ×16, an EU-SILC title ×27). They are different countries' studies published under one programme name, and the country often appears nowhere in the title — only the NADA catalog ID distinguishes them. Any title-based deduplication silently destroys 86 real projects. Identity had to be built on DOI version families instead. Sikt has the mirror-image trap: `NSD0639-1` and `NSD0639-7` look like versions of one study but are distinct sub-studies, while `NSD3314/1` and `NSD3314/2` genuinely are one study twice.

### 4. Survey questionnaires contain every topic, so raw term counts classify everything as "Education"
The most instructive data problem. A household survey questionnaire has a module on education, health and employment for **every respondent regardless of the survey's subject**, and those modules are long. A title is five words. Scoring raw term frequencies therefore let the file text bury the metadata: *Water Sector 2013* classified as **Education**, *Informal Cross Border Trade Survey* as **Education**, both at ~0.18 confidence. The topical signal of a household survey is genuinely diluted by its own instrument. The fix — normalising each field to a distribution before weighting it — moved those to *Water collection, treatment and supply* (0.91) and *Wholesale trade* (0.87).

### 5. A quarter of "primary data files" are archive paperwork, not research content
268 of 1,076 primary data files (25%) are the same handful of documents repeated across projects: `terms_of_use.pdf`, `guidelines_for_publication.pdf`, `Confidentiality Declaration.pdf`, `KS-SF-13-004-EN.PDF`. They are Eurostat/IHSN release paperwork describing the *archive's licensing process*, not the study, and they add identical noise to every project that ships them. They are excluded from project-level classification (any file name appearing in >3 projects), though each is still classified individually since the brief asks for every primary data file to be classified. Note the tension this exposes: under slide 13's definition (`txt, PDF, RTF, DOCX, …`) a terms-of-use PDF *is* a primary data file, which is what makes 267 IHSN projects `QD_PROJECT`.

### 6. The funder is named everywhere and is not the topic
Nearly every IHSN project names the World Bank, UNICEF, UNHCR or WFP throughout its documentation — as producer, sponsor or funder. Treating those names as topical evidence made **`99 Activities of extraterritorial organizations and bodies` the 3rd most common IHSN class, with 42 projects, every one of them wrong**: a UNHCR post-distribution monitoring survey of shelter materials scored 99 because UNHCR paid for it, and a UNICEF child-labour survey scored 99 because UNICEF is on every page. ISIC division 99 means the economic activity *of* an extraterritorial body — staffing an embassy — not "a project such a body funded". Because these names appear in the metadata of almost every project in the catalogue, they discriminate nothing and mislead a great deal, so they are now stop-terms. Division 99 dropped from 42 projects to 0, and those projects moved to the classes they actually belong to (the UNHCR ones to `88 Social work activities without accommodation`). Attribution metadata is a trap: it is the most consistently populated text in the archive and the least topically informative.

### 7. One project genuinely spans many ISIC divisions
A living-standards survey asks about crops, schooling, illness and employment in one instrument. Forcing a single `primary_class` onto it is lossy by construction — the ISIC assumption of one economic activity per unit does not fit a general-purpose household survey. This is mitigated, not solved, by `secondary_class` (populated when a second theme reaches 25% of the primary score) and by `confidence`, which is strongly bimodal: ~0.9 where the title names the domain, ~0.25 where a generic title leaves the file text to decide alone. Reading the class without the confidence would overstate precision.

### 8. ISIC classifies economic activities, not research topics
ISIC is an industrial classification: its unit is an establishment's economic activity. Our units are research projects *about* topics. The mapping is workable for domain-specific surveys (an agricultural survey → division 01) but strains for methodological or cross-cutting work — a survey about survey methodology, or about poverty as such, has no natural ISIC home. Division 72 *Scientific research and development* is technically true of every project here and therefore useless as a class, so it is scored only on explicit R&D language rather than used as a catch-all.

### 9. IHSN licenses remain non-open, which limits what may actually be seeded
Carried over from Part 1 and unresolved: the `LICENSES` table holds access labels (`Access: remote repository`, `Access: data_na`) rather than open-license strings. The brief requires an open license ("No license = closed proprietary, do not use"). On that criterion **most classified projects here would not be seedable into QDArchive** even though their metadata is public and their classification is sound. The classification is still valid work; the licensing is the blocker.

### 10. 300 orphaned IHSN folders on disk are absent from the database
`data/ihsn/` holds 600 project folders but the database describes 300, leftovers from an aborted Part 1 run. Part 2 classifies only what the database describes, since the database is the deliverable and is internally consistent; backfilling would mean re-running Part 1 metadata acquisition. Recorded here as a known data-provenance gap.

---

## Part 2 Deliverables

| File | Step | Purpose |
|---|---|---|
| `23135689-sq26-classification.db` | 4a | The classification database (tagged `classification-results`) |
| `23135689-sq26-classification.xlsx` | 4c | Table: `repository_id`, `project_type`, `project_title`, `primary_class`, `secondary_class`, `no_project_files` — submit on moo.uni1.de |
| `23135689-sq26-classification-report.pdf` | 4d | Per-repository histogram (vector) + top-20 table + comments — submit on moo.uni1.de |

Still to be done **by hand** (they need your login):

- [ ] Submit the XLSX on moo.uni1.de
- [ ] Submit the PDF on moo.uni1.de
- [ ] Fill the Step 4b Google Form once per repository: https://forms.gle/wxTGQFBQbBvFi3N69
- [ ] Upload `data/` to FAUbox / Google Drive (carried over from Part 1)

---

## Part 2 Submission Checklist

- [x] All student databases merged into one, duplicates identified and removed (5), audit trail in `DUPLICATES`
- [x] `type` column of type `PROJECT_TYPE` added to `PROJECTS` with the 4-value CHECK constraint
- [x] PROJECT_TYPE derived from file types using the professor's exact cascade
- [x] Classifier uses **both** base data (files) and metadata
- [x] ISIC Rev. 5 taxonomy from the official UNSD structure file (22 sections, 87 divisions)
- [x] Classified two levels down — to divisions, not just sections
- [x] Tags created for searching (`TAGS` table)
- [x] Classifier run by project type and by repository; projects **and** primary data files classified
- [x] `23135689-sq26-classification.db` committed to repo root
- [x] XLSX with exactly the 6 required columns, in order
- [x] PDF report: per repository — histogram with full class names as bins and counts on top of bars, vector graphics, top-20 rank table, comments
- [x] README Part 2 Technical Challenges section
- [x] 33 unit tests covering the taxonomy, cascade, dedup identity and classifier regressions
- [ ] Git tag `classification-results` pushed
- [ ] XLSX + PDF submitted on moo.uni1.de, Google Form filled per repository

---

## Creating the Git Tags

```bash
# Part 1
git tag part-1-release
# Part 2
git add .
git commit -m "Part 2: Data classification complete"
git tag classification-results
git push origin main --tags
```

---

## Contact

Student: 23135689
Course forum: https://myc.uni1.de/course/view.php?id=23
Professor: dirk.riehle@fau.de