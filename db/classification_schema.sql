-- QDArchive Part 2: Classification Database Schema
-- Student: 23135689
-- Output DB: 23135689-sq26-classification.db
--
-- The six Part 1 tables are carried over unchanged so the classification DB is
-- self-contained. PROJECTS gains the "type" column (PROJECT_TYPE) required by
-- Part 2 Step 1, plus merge provenance columns. Four new tables hold the
-- classification results, the search tags and the duplicate audit trail.

PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- ============================================================
-- REPOSITORIES
-- ============================================================
CREATE TABLE IF NOT EXISTS REPOSITORIES (
    id   INTEGER PRIMARY KEY,
    name TEXT    NOT NULL,
    url  TEXT    NOT NULL
);

-- ============================================================
-- PROJECTS  (+ type, + merge provenance)
-- ============================================================
CREATE TABLE IF NOT EXISTS PROJECTS (
    id                         INTEGER PRIMARY KEY AUTOINCREMENT,
    query_string               TEXT,
    repository_id              INTEGER NOT NULL REFERENCES REPOSITORIES(id),
    repository_url             TEXT    NOT NULL,
    project_url                TEXT    NOT NULL,
    version                    TEXT,
    title                      TEXT    NOT NULL,
    description                TEXT,
    language                   TEXT,
    doi                        TEXT,
    upload_date                TEXT,
    download_date              TEXT    NOT NULL,
    download_repository_folder TEXT    NOT NULL,
    download_project_folder    TEXT    NOT NULL,
    download_version_folder    TEXT,
    download_method            TEXT    NOT NULL
        CHECK(download_method IN ('SCRAPING', 'API-CALL')),

    -- Part 2 Step 1: PROJECT_TYPE enum
    type                       TEXT
        CHECK(type IN ('QDA_PROJECT', 'QD_PROJECT', 'OTHER_PROJECT', 'NOT_A_PROJECT')),

    -- merge provenance (which student DB this row came from)
    source_db                  TEXT,
    source_project_id          INTEGER
);

-- ============================================================
-- FILES
-- ============================================================
CREATE TABLE IF NOT EXISTS FILES (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES PROJECTS(id),
    file_name  TEXT    NOT NULL,
    file_type  TEXT    NOT NULL,
    status     TEXT    NOT NULL
        CHECK(status IN (
            'SUCCEEDED',
            'FAILED_SERVER_UNRESPONSIVE',
            'FAILED_LOGIN_REQUIRED',
            'FAILED_TOO_LARGE'
        )),
    -- QDA / PRIMARY / OTHER / UNKNOWN, derived from file_type
    file_category TEXT
        CHECK(file_category IN ('QDA', 'PRIMARY', 'OTHER', 'UNKNOWN'))
);

-- ============================================================
-- KEYWORDS / PERSON_ROLE / LICENSES
-- ============================================================
CREATE TABLE IF NOT EXISTS KEYWORDS (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES PROJECTS(id),
    keyword    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS PERSON_ROLE (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES PROJECTS(id),
    name       TEXT    NOT NULL,
    role       TEXT    NOT NULL
        CHECK(role IN ('AUTHOR', 'UPLOADER', 'OWNER', 'OTHER', 'UNKNOWN'))
);

CREATE TABLE IF NOT EXISTS LICENSES (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES PROJECTS(id),
    license    TEXT    NOT NULL
);

-- ============================================================
-- PROJECT_CLASSIFICATION  (Part 2 Step 3: the project as the sum of its files)
-- ============================================================
CREATE TABLE IF NOT EXISTS PROJECT_CLASSIFICATION (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id            INTEGER NOT NULL REFERENCES PROJECTS(id),
    primary_class         TEXT,      -- ISIC Rev.5 division code, e.g. '85'
    primary_class_name    TEXT,      -- full class name, e.g. '85 Education'
    primary_section       TEXT,      -- ISIC Rev.5 section letter, e.g. 'Q'
    primary_section_name  TEXT,
    primary_score         REAL,
    secondary_class       TEXT,      -- second-best division, if any
    secondary_class_name  TEXT,
    secondary_section     TEXT,
    secondary_score       REAL,
    confidence            REAL,      -- primary_score / total score, 0..1
    evidence              TEXT,      -- matched terms that drove the decision
    classified_on         TEXT,      -- 'METADATA' / 'METADATA+FILES'
    UNIQUE(project_id)
);

-- ============================================================
-- FILE_CLASSIFICATION  (Part 2 Step 3: each primary data file)
-- ============================================================
CREATE TABLE IF NOT EXISTS FILE_CLASSIFICATION (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id              INTEGER NOT NULL REFERENCES FILES(id),
    project_id           INTEGER NOT NULL REFERENCES PROJECTS(id),
    primary_class        TEXT,
    primary_class_name   TEXT,
    primary_section      TEXT,
    primary_score        REAL,
    secondary_class      TEXT,
    secondary_class_name TEXT,
    secondary_score      REAL,
    confidence           REAL,
    evidence             TEXT,
    UNIQUE(file_id)
);

-- ============================================================
-- TAGS  (Part 2 Step 2: "Also consider creating tags for searching")
-- ============================================================
CREATE TABLE IF NOT EXISTS TAGS (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES PROJECTS(id),
    tag        TEXT    NOT NULL,
    source     TEXT,   -- KEYWORD / TITLE / ISIC / FILETYPE / METHOD
    UNIQUE(project_id, tag)
);

-- ============================================================
-- DUPLICATES  (Part 2 Step 1: audit trail of removed duplicates)
-- ============================================================
CREATE TABLE IF NOT EXISTS DUPLICATES (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    kept_project_id  INTEGER REFERENCES PROJECTS(id),
    dropped_source_db      TEXT,
    dropped_source_id      INTEGER,
    dropped_project_url    TEXT,
    dropped_doi            TEXT,
    reason           TEXT
);

-- ============================================================
-- SOURCE_DATABASES  (merge provenance)
-- ============================================================
CREATE TABLE IF NOT EXISTS SOURCE_DATABASES (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name     TEXT NOT NULL,
    merged_on     TEXT NOT NULL,
    project_count INTEGER,
    UNIQUE(file_name)
);

CREATE INDEX IF NOT EXISTS idx_files_project    ON FILES(project_id);
CREATE INDEX IF NOT EXISTS idx_keywords_project ON KEYWORDS(project_id);
CREATE INDEX IF NOT EXISTS idx_projects_type    ON PROJECTS(type);
CREATE INDEX IF NOT EXISTS idx_projects_repo    ON PROJECTS(repository_id);
