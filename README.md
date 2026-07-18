# Texas Analyst Job Finder

A local Python automation tool that searches multiple job sources for analyst-track roles (Data Analyst, Business Analyst, BI Analyst, and related titles) in Texas and US-remote positions, filters and deduplicates the results, scores each job against your resume(s), checks your LinkedIn connections for possible referrals, and produces a single formatted Excel workbook you can work from.

The tool runs entirely on your own machine. It does not use any paid API, browser-automation/CAPTCHA-bypass technique, or cloud service — it only calls public job-board endpoints and open-source Python libraries.

---

## Table of contents

- [Business problem](#business-problem)
- [Main features](#main-features)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Prerequisites](#prerequisites)
- [Python virtual environment setup](#python-virtual-environment-setup)
- [Installation](#installation)
- [Dependency installation](#dependency-installation)
- [Configuration](#configuration)
- [Input and output folders](#input-and-output-folders)
- [Running the application](#running-the-application)
- [Expected output files](#expected-output-files)
- [Example execution flow](#example-execution-flow)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations)
- [Security and credential handling](#security-and-credential-handling)
- [Future improvements](#future-improvements)

---

## Business problem

Job seekers targeting analyst roles typically have to check several job boards and dozens of individual company career pages every day, manually re-reading postings to judge fit and manually cross-referencing their network for warm-introduction opportunities. This is slow, repetitive, and easy to fall behind on — especially when searching across many related titles (Data Analyst, BI Analyst, Reporting Analyst, Power BI Developer, etc.).

This project automates that process for a Texas-based (or US-remote-open) analyst job search:

- It runs one broad search across many analyst job titles at once, instead of one search per title.
- It also checks a curated list of individual company career pages (via their public applicant-tracking-system APIs) that would otherwise require visiting each site manually.
- It removes duplicate postings that appear on more than one board.
- It scores every remaining job against your resume so you can prioritize which ones to apply to first.
- It flags companies where you may already have a connection, using an exported LinkedIn connections file.
- It writes everything to one Excel file that is easy to sort, filter, and act on.

## Main features

| Feature | Description |
|---|---|
| Broad job-board search | Uses [JobSpy](https://github.com/speedyapply/JobSpy) to search LinkedIn for a configurable list of analyst job titles across Texas. |
| Direct company-site search | Optionally queries Greenhouse, Lever, and Ashby public job-board APIs for companies you list in `sources.yaml`. |
| Cross-source deduplication | Jobs seen from more than one source are merged, preferring the version with a direct (non-aggregator) apply link. |
| Title/location/recency filtering | Keeps only jobs that match configured analyst role keywords, are in Texas or (optionally) US-remote, and are not excluded by seniority/clearance/unpaid keywords. |
| "New since last run" tracking | A local SQLite database records every job ever seen so each run can report which postings are new. |
| Resume matching | Scores each job against your resume(s) using TF-IDF cosine similarity plus a keyword skills-overlap score, and reports matching/missing skills. |
| Referral matching | Cross-references each job's company against a CSV export of your LinkedIn connections to flag possible referral opportunities. |
| Formatted Excel export | Produces a styled, filterable, hyperlinked `.xlsx` workbook with a "New Jobs" sheet and a "Run Summary" sheet. |
| Safe collection | Each data source is wrapped in error handling — if one source fails or times out, the run continues with the remaining sources. |

## Technology stack

| Layer | Technology |
|---|---|
| Language | Python (project's `.venv` was created with Python 3.14; see [Prerequisites](#prerequisites) for the recommended version) |
| Job search | [python-jobspy](https://pypi.org/project/python-jobspy/) (LinkedIn scraping) |
| Direct-source HTTP calls | `requests`, `beautifulsoup4` (Greenhouse HTML description parsing) |
| Data handling | `pandas` |
| Resume parsing | `PyMuPDF` (`fitz`) for PDF, `python-docx` for `.docx` |
| Resume/job matching | `scikit-learn` (`TfidfVectorizer`, `cosine_similarity`) |
| Excel export/styling | `openpyxl` |
| Configuration | `PyYAML` (`config.yaml`, `sources.yaml`) |
| Persistence | SQLite (`data/jobs.db`), via Python's built-in `sqlite3` |

## Repository structure

```
texas_analyst_job_finder/
├── app/
│   ├── main.py                     # Orchestrates a full run: collect → dedupe → filter → score → export
│   ├── database.py                 # SQLite connection + "seen job" upsert logic
│   ├── models.py                   # Job dataclass (the record type passed between all stages)
│   ├── collectors/
│   │   ├── jobspy_collector.py     # Broad search via python-jobspy (LinkedIn)
│   │   ├── greenhouse.py           # Greenhouse job-board API collector
│   │   ├── lever.py                # Lever job-board API collector
│   │   └── ashby.py                # Ashby job-board API collector
│   ├── filters/
│   │   └── job_filters.py          # Title, location, and recency filtering logic
│   ├── matching/
│   │   ├── resume_matcher.py       # Resume parsing + TF-IDF/skill scoring
│   │   └── referral_matcher.py     # LinkedIn-connections CSV matching
│   └── exporters/
│       └── excel_exporter.py       # Formatted .xlsx workbook generation
├── data/
│   └── jobs.db                     # SQLite database of previously seen jobs (auto-created; gitignored)
├── input/
│   ├── MasterResume.pdf                       # Your resume (PDF) — used for scoring
│   ├── Data Analyst_RN_Master.docx            # A second, role-specific resume (DOCX) — used for scoring
│   └── linkedin_connections_template.csv      # Template for your referral-matching contact list
├── output/
│   └── Texas_Analyst_Jobs.xlsx     # Generated workbook (auto-created; gitignored)
├── config.yaml                      # Main project configuration (search terms, filters, file paths)
├── sources.yaml                     # Registry of direct company career-page boards to query
├── requirements.txt                 # Python dependencies
├── setup_project.bat                # Creates the virtual environment and installs dependencies
├── run_job_finder.bat               # Activates the virtual environment and runs the app
├── .gitignore
└── README.md
```

> `ARCHITECTURE.md` documents how these pieces fit together in detail, including diagrams.

## Prerequisites

- **Windows** with PowerShell or Command Prompt.
- **Python** installed and available as `py` (Python launcher) or `python` on your `PATH`.
  - The existing `.venv` in this project was built with **Python 3.14.5**. The original project notes recommended **Python 3.12**. Either should work, but if you hit dependency build issues on a very new Python version, fall back to 3.12.
- **Internet access**, since the app calls live job-board APIs (JobSpy/LinkedIn, Greenhouse, Lever, Ashby).
- No API keys are required for the sources currently implemented (see [Security and credential handling](#security-and-credential-handling)).

## Python virtual environment setup

The project uses a local virtual environment (`.venv`) so dependencies stay isolated from your system Python. You can create it manually or use `setup_project.bat` (see [Running the application](#running-the-application)).

> Activation differs between shells: PowerShell and Command Prompt use different activation scripts, both installed automatically by `py -m venv`. Use the block that matches your terminal.

**PowerShell:**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
```

If PowerShell blocks the script with a message like *"running scripts is disabled on this system,"* see [Troubleshooting](#troubleshooting).

**Command Prompt:**

```bat
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip setuptools wheel
```

To deactivate the environment later (same command in both shells):

```
deactivate
```

## Installation

1. Clone or download this repository.
2. Open the project folder in your terminal or VS Code.
3. Create and activate the virtual environment (see above), or run `setup_project.bat`.
4. Install dependencies (see next section).

## Dependency installation

With the virtual environment activated:

```powershell
pip install -r requirements.txt
```

`requirements.txt` currently specifies:

```
requests>=2.32
beautifulsoup4>=4.12
pandas>=2.3
openpyxl>=3.1
python-docx>=1.1
PyMuPDF>=1.24
scikit-learn>=1.6
PyYAML>=6.0
python-jobspy
```

> `python-jobspy` has no minimum version pinned in this repository. If you need reproducible installs, consider pinning it explicitly (see [Future improvements](#future-improvements)).

## Configuration

### `config.yaml`

This is the main configuration file. Review and edit these sections before running:

| Section | Key | Purpose |
|---|---|---|
| `project` | `name`, `timezone` | Metadata only; `timezone` is currently not read by the application code. |
| `search` | `locations` | Present in the file but **not currently read by any application code** — the Texas location passed to the JobSpy search is hardcoded (`location="Texas"` in `app/main.py`), not sourced from this key. Treat it as documentation-only today. |
| `search` | `broad_search_terms` | Job titles searched one-by-one via JobSpy (e.g. "Data Analyst", "Business Intelligence Analyst"). |
| `search` | `role_keywords` | Keywords a job **title** must contain (after the broad search) to pass filtering. |
| `search` | `excluded_title_keywords` | Keywords that disqualify a job if present in the title (e.g. `director`, `intern`, `security clearance`). |
| `search` | `max_age_hours` | Maximum posting age, in hours, used by the **post-collection recency filter** (`is_recent()` in `app/filters/job_filters.py`; currently `720` = 30 days). This value is also passed to the JobSpy collector as `hours_old`, but the current collector code does not forward it to the underlying `scrape_jobs()` call, so it does **not** limit the age of results at the JobSpy/LinkedIn query level — only the after-the-fact filter enforces it (see [Known limitations](#known-limitations)). |
| `search` | `results_per_search` | Max results requested per JobSpy search term (currently `1000`). |
| `search` | `include_us_remote` | Whether US-remote postings (in addition to Texas) are kept. |
| `jobspy` | `enabled`, `sites` | Turns broad search on/off and selects which job sites JobSpy queries. **Only `linkedin` is currently supported by the collector code**, even though JobSpy itself supports more sites — see [Known limitations](#known-limitations). |
| `direct_sources` | `enabled`, `registry_path` | Turns direct company-board collection on/off and points to `sources.yaml`. **This is `false` by default in the current configuration**, so entries in `sources.yaml` will not run until you set it to `true`. |
| `files` | `master_resume_pdf`, `data_analyst_resume_docx`, `referrals_csv` | Paths to your resume files and referral CSV, relative to the project root. |
| `output` | `excel_path`, `database_path` | Where the workbook and the "seen jobs" SQLite database are written. |

### `sources.yaml`

This is the registry of individual company job boards to query directly, used only when `direct_sources.enabled: true` in `config.yaml`. It has three lists, one per supported applicant-tracking system:

```yaml
greenhouse_boards:
  - board_token: andurilindustries
    company: Anduril Industries
    enabled: true

lever_sites: []

ashby_boards: []
```

- `greenhouse_boards` entries need `board_token` (the identifier in the company's public Greenhouse API URL) and `company` (a display name).
- `lever_sites` entries need `site` and `company`.
- `ashby_boards` entries need `board_name` and `company`.
- Each entry may set `enabled: false` to skip it without deleting it.

To add a company, find its public board token/site/board name (visible in the URL of its public careers page when it's hosted on Greenhouse, Lever, or Ashby) and add an entry to the matching list.

## Input and output folders

### `input/`

| File | Purpose | Required? |
|---|---|---|
| `MasterResume.pdf` | Primary resume used for match scoring. Path is set via `files.master_resume_pdf`. | Recommended — scoring falls back to `match_score = 0` and `"No readable resume found"` if neither resume is readable. |
| `Data Analyst_RN_Master.docx` | Secondary, role-specific resume also used for scoring; the tool picks whichever resume scores higher for each job. Path is set via `files.data_analyst_resume_docx`. | Optional, but recommended. |
| `linkedin_connections_template.csv` | Template showing the expected columns (`Name, Company, Position, Email, Connection Type`) for referral matching. | N/A — this is only a template. |
| `linkedin_connections.csv` | **You must create this yourself** by copying the template and filling it in with your actual LinkedIn connections export. Path is set via `files.referrals_csv`. This file is gitignored so your contacts are never committed. | Optional — if absent, every job's `referral_possible` is set to `"Unknown"`. |

### `output/`

| File | Purpose |
|---|---|
| `Texas_Analyst_Jobs.xlsx` | The generated workbook (see [Expected output files](#expected-output-files)). Path is set via `output.excel_path`. |

### `data/`

| File | Purpose |
|---|---|
| `jobs.db` | SQLite database that records every job the tool has ever seen (keyed by source + source job ID), used to determine which jobs are "new since last run". Path is set via `output.database_path`. Auto-created on first run if it doesn't exist. |

## Running the application

### Option 1 — Python commands

**PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
python -m app.main
```

**Command Prompt:**

```bat
.venv\Scripts\activate.bat
python -m app.main
```

### Option 2 — `setup_project.bat`

Run once (or whenever you need to rebuild the environment):

```powershell
.\setup_project.bat
```

This script:
1. Creates `.venv` using `py -m venv .venv`.
2. Activates it.
3. Upgrades `pip`, `setuptools`, and `wheel`.
4. Installs everything in `requirements.txt`.

### Option 3 — `run_job_finder.bat`

Run this each time you want to search for jobs:

```powershell
.\run_job_finder.bat
```

This script:
1. Checks that `.venv\Scripts\python.exe` exists (prints an error and exits if `setup_project.bat` hasn't been run yet).
2. Activates the virtual environment.
3. Runs `python -m app.main`.
4. Pauses so you can read the console output before the window closes.

Either `.bat` file can also be double-clicked directly in File Explorer.

## Expected output files

Each run of `python -m app.main` produces:

1. **`output/Texas_Analyst_Jobs.xlsx`** (or the path configured in `output.excel_path`), containing:
   - **"New Jobs" sheet** — one row per qualified job, sorted by `match_score` descending, with columns: `title, company, location, work_type, employment_type, salary, posted_at, first_seen_at, match_score, matching_skills, missing_skills, best_resume, referral_possible, referral_contact, apply_url, source`. The header row is bold with a yellow fill, the sheet has frozen header row + autofilter, and `apply_url` cells are clickable hyperlinks.
   - **"Run Summary" sheet** — two metrics: `Jobs exported` (row count) and `Generated at` (timestamp).
   - If the target `.xlsx` file is already open (locked) in Excel, the tool automatically writes to a timestamped filename instead (e.g. `Texas_Analyst_Jobs_20260718_143000.xlsx`) rather than failing.
2. **`data/jobs.db`** (or the path configured in `output.database_path`) — updated/created with a row per job ever seen, used to compute "new since last run" on every run.

There is currently **no separate log file** produced — all progress and diagnostic messages are printed to the console only (see [Known limitations](#known-limitations)).

## Example execution flow

A typical console run looks like this (abbreviated):

```
============================================================
Starting broad job-board searches
============================================================

JobSpy enabled: True
JobSpy sites: ['linkedin']
Broad search terms: ['Data Analyst', 'Senior Data Analyst', ...]

Broad search - Data Analyst: collected 42 jobs
Broad search - Senior Data Analyst: collected 18 jobs
...

Broad-search jobs collected: 612

============================================================
Starting direct-source searches
============================================================
Direct sources are disabled.

Direct-source jobs collected: 0

============================================================
Raw jobs collected: 612
After cross-portal deduplication: 588
Qualified Texas/remote analyst jobs: 134
New since last run: 27
Excel: output\Texas_Analyst_Jobs.xlsx
============================================================
```

If a source fails (e.g. a network timeout or a rate limit), you'll see a line like:

```
Broad search - SQL Analyst: skipped — HTTPError: 429 Client Error: Too Many Requests
```

and the run continues with the remaining sources.

## Troubleshooting

| Symptom | Likely cause | Suggested fix |
|---|---|---|
| `run_job_finder.bat` prints "Virtual environment not found." | `setup_project.bat` hasn't been run yet, or `.venv` was deleted. | Run `setup_project.bat` first. |
| `ModuleNotFoundError` when running `python -m app.main` | Virtual environment not activated, or dependencies not installed. | Activate the venv (`.venv\Scripts\Activate.ps1` in PowerShell, or `.venv\Scripts\activate.bat` in Command Prompt), then run `pip install -r requirements.txt`. |
| PowerShell error: *"...cannot be loaded because running scripts is disabled on this system."* | PowerShell's default execution policy blocks running `.ps1` scripts, including the venv's `Activate.ps1`. | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that PowerShell session (affects only the current window), then retry `.venv\Scripts\Activate.ps1` — or switch to Command Prompt and use `.venv\Scripts\activate.bat` instead. |
| A source logs `skipped — HTTPError: ...` | The job board rate-limited or blocked the request, or the `board_token`/`site`/`board_name` in `sources.yaml` is wrong or the board no longer exists. | Re-run later; verify the identifier by visiting the company's public careers page URL. |
| Every job shows `referral_possible = Unknown` | `input/linkedin_connections.csv` does not exist. | Copy `input/linkedin_connections_template.csv` to `input/linkedin_connections.csv` and fill it in with your exported connections. |
| Every job shows `match_score = 0` and `best_resume = "No readable resume found"` | Neither resume file exists at the configured path, or both failed to parse. | Confirm `files.master_resume_pdf` / `files.data_analyst_resume_docx` in `config.yaml` point to real, readable files. |
| Excel export fails or creates a file like `Texas_Analyst_Jobs_20260718_143000.xlsx` instead of overwriting | The original `.xlsx` is open in Excel and locked. | Close the workbook before re-running, or use the timestamped copy that was created automatically. |
| Direct-source (Greenhouse/Lever/Ashby) companies never appear in results | `direct_sources.enabled` is `false` in `config.yaml` (this is the default). | Set `direct_sources.enabled: true` in `config.yaml`. |
| `FileNotFoundError: Configuration file not found: config.yaml` | The app was run from a directory other than the project root. | Run `python -m app.main` from the project's root folder (where `config.yaml` lives), or use `run_job_finder.bat`, which `cd`s there automatically. |
| Very few or zero jobs returned from JobSpy/LinkedIn | LinkedIn scraping is inherently rate-limited and may block frequent automated requests. | Reduce run frequency (e.g. once daily), avoid running back-to-back, and do not attempt to bypass blocks with CAPTCHA solvers or similar evasion tools. |

## Known limitations

- **No zero-cost tool can guarantee complete coverage.** Job boards may rate-limit, change their page/API structure, or block automated access at any time.
- **JobSpy currently only queries LinkedIn** in this codebase (`SUPPORTED_SITES = ["linkedin"]` in `app/collectors/jobspy_collector.py`), even though the underlying `python-jobspy` library supports additional sites (e.g. Indeed, ZipRecruiter, Glassdoor, Google). Adding another site to `jobspy.sites` in `config.yaml` will only take effect if it is also supported by the installed `python-jobspy` version and passed through correctly.
- **`max_age_hours` does not limit the JobSpy/LinkedIn query itself.** `app/collectors/jobspy_collector.py:collect_jobspy` accepts an `hours_old` argument (populated from `search.max_age_hours`) but does not forward it to the underlying `scrape_jobs()` call. Recency is only enforced afterward, by `is_recent()` in `app/filters/job_filters.py` — so broad searches may return, and then discard, postings older than `max_age_hours`.
- **`search.locations` in `config.yaml` is not read by any application code.** The Texas location used in broad searches is hardcoded (`location="Texas"`) in `app/main.py:collect_broad_jobs`.
- **Direct-source collection is disabled by default** (`direct_sources.enabled: false`), even though `sources.yaml` ships with one example Greenhouse board configured.
- **No retry logic.** Each collector (Greenhouse, Lever, Ashby) makes a single HTTP request with a 30-second timeout; a transient failure simply causes that source to be skipped for the run rather than retried.
- **No persistent logging.** All progress and error messages go to the console only; there is no log file, despite `logs/*.log` being present in `.gitignore` (this appears to be a leftover/placeholder entry, since no logging code exists in the current codebase).
- **No automated test suite** currently exists in this repository.
- **Recency filtering degrades gracefully but silently.** If a job posting has no `posted_at` date, or the date can't be parsed, `is_recent()` treats it as recent by default (see `app/filters/job_filters.py`) rather than excluding or flagging it.
- **Resume/job matching is approximate.** Scoring combines TF-IDF cosine similarity (65%) with keyword overlap against a fixed, hardcoded skills list (35%) in `app/matching/resume_matcher.py`; it is a heuristic ranking aid, not a guarantee of fit.
- **Referral matching is a simple substring match** on the company name against your connections CSV — it is not name/alias aware and may miss connections listed under a different company name (e.g. an abbreviation or former employer name).
- **`config.yaml`'s `project.timezone`** is present but not currently read or used anywhere in the application code.

## Security and credential handling

- **No API keys or secrets are required or stored** by any part of this codebase. All data sources used (JobSpy/LinkedIn public search, Greenhouse, Lever, and Ashby public job-board APIs) are queried without authentication.
- **Your resume files** (`input/MasterResume.pdf`, `input/Data Analyst_RN_Master.docx`) and **your referral contacts** (`input/linkedin_connections.csv`) contain personal information. `input/linkedin_connections.csv` is excluded from version control via `.gitignore`; the resume files are **not** currently excluded — review `.gitignore` and add them if you do not want them committed to a shared or public repository.
- **The generated Excel workbook (`output/*.xlsx`) and the SQLite database (`data/*.db`)** are excluded from version control via `.gitignore`, since they may contain personal search history and results.
- **Do not commit** `input/linkedin_connections.csv`, resumes, or any output files to a public repository.
- **Do not use CAPTCHA-bypass tools, headless-browser stealth plugins, IP-rotation/proxy evasion services, or other anti-detection techniques** with this tool. It is designed to work within the rate limits and terms of the public endpoints it calls; running it once daily, as suggested in the original project notes, is the safest usage pattern.
- Review each company's careers-page terms of use before adding it to `sources.yaml`, since automated collection frequency and acceptable use vary by site.

## Future improvements

The following are reasonable next steps based on gaps observed in the current implementation — none of these are implemented today:

- Add real file-based logging (e.g. Python's `logging` module writing to a `logs/` directory) to match the existing `.gitignore` entry and make historical runs auditable.
- Pin an explicit minimum version for `python-jobspy` in `requirements.txt` for reproducible installs.
- Add automated tests (unit tests for filtering, deduplication, and scoring logic; integration tests with mocked HTTP responses for the collectors).
- Add retry/backoff logic to the Greenhouse, Lever, and Ashby collectors for transient network failures.
- Forward `hours_old` from `collect_jobspy` through to the underlying `scrape_jobs()` call so broad searches are age-limited at the source, not only by the after-the-fact recency filter.
- Either wire `search.locations` into the broad-search call (instead of the current hardcoded `"Texas"`) or remove the unused key from `config.yaml` to avoid confusion.
- Support additional JobSpy-backed sites (e.g. Indeed) if compatible with the installed `python-jobspy` version.
- Add command-line arguments (e.g. `--config`, `--dry-run`) instead of relying solely on `config.yaml`.
- Make the hardcoded skills list in `app/matching/resume_matcher.py` configurable via `config.yaml`.
- Add a `.gitignore` entry for resume files under `input/` if personal documents should never be committed.
