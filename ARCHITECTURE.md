# Architecture — Texas Analyst Job Finder

This document describes how the Texas Analyst Job Finder is built internally: its components, data flow, configuration flow, error handling, and the design decisions visible in the current code. It is intended for developers maintaining or extending the project, and for technical stakeholders who want to understand how the system behaves without reading the source directly.

> This document describes the system **as implemented today**. Anything not yet built is called out explicitly in [§12 Current technical limitations](#12-current-technical-limitations) and [§13 Recommended future architecture improvements](#13-recommended-future-architecture-improvements) — it is not implied elsewhere.

---

## 1. High-level architecture overview

The application is a **single-process, single-run batch script**, invoked via `python -m app.main`. There is no web server, no background scheduler, and no persistent process — each invocation performs one complete collect → filter → score → export cycle and then exits. Recurrence (e.g. "run once daily") is left to the user (manually, or via an external scheduler such as Windows Task Scheduler), and is not implemented in-code.

The system is organized into five layers, each a Python subpackage under `app/`:

| Layer | Package | Responsibility |
|---|---|---|
| Orchestration | `app/main.py` | Loads configuration, calls each layer in sequence, prints run summary. |
| Collection | `app/collectors/` | Retrieves raw job postings from external sources. |
| Filtering | `app/filters/` | Decides which collected jobs are relevant. |
| Matching | `app/matching/` | Scores jobs against resumes and checks for referral opportunities. |
| Export | `app/exporters/` | Writes the final Excel workbook. |

A shared data model (`app/models.py`) and a persistence layer (`app/database.py`) are used across these layers.

## 2. Purpose of every major folder and file

```
texas_analyst_job_finder/
├── app/                  # All application source code (see §3 below)
├── data/
│   └── jobs.db           # SQLite store of every job ever seen, for "new since last run" tracking
├── input/                # User-supplied documents consumed by the app (resumes, referral CSV)
├── output/                # Generated Excel workbook(s) — the primary deliverable of a run
├── config.yaml            # Primary run configuration: search terms, filters, file paths
├── sources.yaml            # Registry of direct company job-board endpoints (Greenhouse/Lever/Ashby)
├── requirements.txt        # Pinned (minimum-version) Python dependencies
├── setup_project.bat      # One-time environment bootstrap script (Windows)
├── run_job_finder.bat     # Repeatable run script (Windows)
└── .gitignore              # Excludes venv, caches, generated outputs, and the real referral CSV
```

### `app/` — application code

| File | Role |
|---|---|
| `app/main.py` | Entry point and orchestrator. Loads YAML config, runs broad + direct collection, deduplicates, filters, persists "seen" state, scores/matches, exports Excel, prints a summary. |
| `app/models.py` | Defines the `Job` dataclass — the single record type that flows through every stage of the pipeline. |
| `app/database.py` | Opens/creates the SQLite database and implements `mark_seen()`, the upsert that both records a job and reports whether it is new. |
| `app/collectors/jobspy_collector.py` | Wraps the third-party `python-jobspy` library to search LinkedIn broadly by job title, and converts its `pandas.DataFrame` result into `Job` objects. |
| `app/collectors/greenhouse.py` | Calls a single company's public Greenhouse Job Board API and converts the JSON response into `Job` objects. |
| `app/collectors/lever.py` | Calls a single company's public Lever Postings API and converts the JSON response into `Job` objects. |
| `app/collectors/ashby.py` | Calls a single company's public Ashby Job Board API and converts the JSON response into `Job` objects. |
| `app/filters/job_filters.py` | Pure functions that decide whether a `Job` should be kept, based on title keywords, location/remote status, and posting age. |
| `app/matching/resume_matcher.py` | Reads resume files (PDF/DOCX), extracts a fixed skills vocabulary, and scores each job against each resume using TF-IDF cosine similarity + skill overlap. |
| `app/matching/referral_matcher.py` | Reads the user's LinkedIn-connections CSV and flags whether a job's company matches a known contact. |
| `app/exporters/excel_exporter.py` | Converts the final job list into a formatted, multi-sheet `.xlsx` workbook via `pandas` and `openpyxl`. |

### `data/`, `input/`, `output/`

- **`data/jobs.db`** — the only persistent state the application maintains between runs. Auto-created on first run (`Path(db_path).parent.mkdir(...)` + `CREATE TABLE IF NOT EXISTS`). Excluded from git via `.gitignore` (`data/*.db`).
- **`input/`** — read-only inputs supplied by the user: two resumes (`MasterResume.pdf`, `Data Analyst_RN_Master.docx`) and a referral contacts CSV. Only `linkedin_connections_template.csv` is version-controlled; the real `linkedin_connections.csv` is gitignored because it contains personal contact data.
- **`output/`** — write target for the generated workbook. The observed `~$Texas_Analyst_Jobs.xlsx` file is a standard Microsoft Excel lock/temp file created when the workbook is open in Excel, not something the application itself generates.

### Root configuration and scripts

- **`config.yaml`** — single source of truth for search terms, filtering rules, file paths, and feature toggles (`jobspy.enabled`, `direct_sources.enabled`). Loaded once per run by `app/main.py:load_yaml`.
- **`sources.yaml`** — a separate registry file, loaded conditionally (only if `direct_sources.enabled: true`), listing which companies' Greenhouse/Lever/Ashby boards to query.
- **`requirements.txt`** — dependency list, installed by `setup_project.bat` or manually via `pip install -r requirements.txt`.
- **`setup_project.bat`** — creates `.venv`, upgrades packaging tools, installs dependencies. Intended to be run once per machine (or after dependency changes).
- **`run_job_finder.bat`** — guards on the virtual environment existing, then runs `python -m app.main`. Intended to be run every time the user wants to search.

## 3. Application components and their responsibilities

```mermaid
flowchart TB
    subgraph Orchestration
        MAIN["app/main.py<br/>main()"]
    end

    subgraph Collection["Collection layer"]
        JS["jobspy_collector.py<br/>collect_jobspy()"]
        GH["greenhouse.py<br/>collect_greenhouse()"]
        LV["lever.py<br/>collect_lever()"]
        AS["ashby.py<br/>collect_ashby()"]
    end

    subgraph Processing["Filtering & dedup (in main.py)"]
        DEDUP["deduplicate_jobs()"]
        FILT["job_filters.py<br/>keep_job()"]
    end

    subgraph Persistence
        DB["database.py<br/>connect() / mark_seen()"]
        SQLITE[("data/jobs.db")]
    end

    subgraph Scoring["Matching layer"]
        RES["resume_matcher.py<br/>load_resumes() / score_job()"]
        REF["referral_matcher.py<br/>load_referrals() / match_referral()"]
    end

    subgraph Export
        XL["excel_exporter.py<br/>export_jobs()"]
    end

    CFG[("config.yaml")]
    SRC[("sources.yaml")]
    RESUMES[("input/*.pdf, *.docx")]
    RCSV[("input/linkedin_connections.csv")]
    OUT[("output/Texas_Analyst_Jobs.xlsx")]

    CFG --> MAIN
    SRC --> MAIN
    MAIN --> JS --> MAIN
    MAIN --> GH --> MAIN
    MAIN --> LV --> MAIN
    MAIN --> AS --> MAIN
    MAIN --> DEDUP --> FILT --> MAIN
    MAIN --> DB --> SQLITE
    RESUMES --> RES
    MAIN --> RES --> MAIN
    RCSV --> REF
    MAIN --> REF --> MAIN
    MAIN --> XL --> OUT
```

### Component responsibilities

- **`main.py`** owns the entire control flow. It contains no business logic of its own beyond deduplication (`deduplicate_jobs`, `job_identity`, `is_direct_url`) and light orchestration helpers (`load_yaml`, `safely_collect`, `collect_broad_jobs`, `collect_direct_jobs`).
- **Collectors** are independent and interchangeable: each exposes a single function that takes source-specific arguments and returns `list[Job]`. None of them know about configuration, filtering, or each other.
- **`job_filters.py`** is pure and stateless — `keep_job(job, config)` takes a `Job` and the full config dict and returns a boolean. It has no side effects and does not mutate the job.
- **`database.py`** is the only component that touches SQLite. It exposes exactly two functions (`connect`, `mark_seen`) and encapsulates the upsert logic (insert-if-absent / update-if-present) for the "seen jobs" ledger.
- **Matchers** (`resume_matcher.py`, `referral_matcher.py`) both follow a load-once/apply-many pattern: `load_resumes`/`load_referrals` are called once per run, and `score_job`/`match_referral` are then applied per job, mutating the `Job` object in place and also returning it.
- **`excel_exporter.py`** is the only component that touches the filesystem for output. It handles file-lock fallback, column ordering, sorting, and all worksheet styling in one function, `export_jobs`.

## 4. End-to-end data flow

```mermaid
sequenceDiagram
    participant User
    participant Main as app.main
    participant Cfg as config.yaml / sources.yaml
    participant JobSpy as jobspy_collector (LinkedIn)
    participant Direct as greenhouse / lever / ashby
    participant DB as database.py (jobs.db)
    participant Resume as resume_matcher
    participant Referral as referral_matcher
    participant Excel as excel_exporter

    User->>Main: python -m app.main
    Main->>Cfg: load_yaml("config.yaml")
    Cfg-->>Main: config dict

    Main->>JobSpy: collect_jobspy(term, Texas, ...) per broad_search_term
    JobSpy-->>Main: list[Job] (broad_jobs)

    alt direct_sources.enabled == true
        Main->>Cfg: load_yaml("sources.yaml")
        Cfg-->>Main: registry dict
        Main->>Direct: collect_greenhouse / collect_lever / collect_ashby per enabled entry
        Direct-->>Main: list[Job] (direct_jobs)
    else direct_sources.enabled == false
        Main-->>Main: direct_jobs = []
    end

    Main->>Main: deduplicate_jobs(broad_jobs + direct_jobs)
    Main->>Main: filter with keep_job() per job (title, location, recency)

    Main->>DB: connect(database_path)
    loop for each qualified job
        Main->>DB: mark_seen(conn, job)
        DB-->>Main: is_new (bool)
    end

    Main->>Resume: load_resumes(config)
    Resume-->>Main: {resume_filename: resume_text}
    Main->>Referral: load_referrals(referrals_csv)
    Referral-->>Main: DataFrame of contacts

    loop for each qualified job
        Main->>Resume: score_job(job, resumes)
        Main->>Referral: match_referral(job, referrals_df)
    end

    Main->>Excel: export_jobs(qualified_jobs, excel_path)
    Excel-->>Main: actual_output_path (may be timestamped if file was locked)

    Main-->>User: console summary (raw/deduped/qualified/new counts, output path)
```

### Narrative walkthrough

1. **Configuration load.** `main()` calls `load_yaml("config.yaml")`, raising `FileNotFoundError` immediately if the file is missing (no silent defaulting at this stage).
2. **Broad collection.** For every entry in `search.broad_search_terms`, `collect_broad_jobs` calls `collect_jobspy` once (one LinkedIn search per title), passing a hardcoded `location="Texas"` (the `search.locations` config key is not read here or anywhere else in the codebase), `hours_old=search.max_age_hours`, `results_wanted=search.results_per_search`, and `sites=jobspy.sites`. **`collect_jobspy` accepts `hours_old` but does not forward it to the underlying `scrape_jobs()` call** (see `app/collectors/jobspy_collector.py:163-181`), so the JobSpy/LinkedIn query itself is not age-limited — only the later `is_recent()` filter (step 5 below) enforces `max_age_hours`. Each call is wrapped by `safely_collect`, which catches all exceptions, prints a one-line status, and returns `[]` on failure so the loop is never interrupted.
3. **Direct collection.** If `direct_sources.enabled` is `true`, `collect_direct_jobs` loads `sources.yaml` and iterates its three lists (`greenhouse_boards`, `lever_sites`, `ashby_boards`), calling the matching collector for each `enabled` (default-true) entry, again through `safely_collect`.
4. **Deduplication.** `deduplicate_jobs` builds an identity key per job — `(company, title, location)`, lowercased/stripped — and keeps one `Job` per key. If a duplicate is found, the version with a "direct" apply URL (i.e. not on `linkedin.com`, `indeed.com`, `ziprecruiter.com`, `glassdoor.com`, or `google.com`, per `is_direct_url`) wins over an aggregator-hosted link. Jobs whose identity key is entirely empty are dropped.
5. **Filtering.** `keep_job(job, config)` is applied to every deduplicated job, combining three independent checks from `job_filters.py`:
   - `title_matches` — title must contain at least one `role_keywords` term and none of the `excluded_title_keywords` terms (case-insensitive, whitespace-normalized substring matching).
   - `location_matches` — location string (or work type) must indicate Texas, or (if `include_us_remote` is true) a remote-US phrase.
   - `is_recent` — parses `job.posted_at` as ISO-8601 and compares to `max_age_hours`; jobs with a missing or unparsable date are treated as recent (kept), not excluded.
6. **Persistence / "new" tracking.** For every job that passed filtering, `mark_seen(connection, job)` looks up the `(source, source_job_id)` primary key in `data/jobs.db`. If found, it updates the mutable fields and `last_seen_at`, sets `job.first_seen_at` from the stored value, and returns `False`. If not found, it inserts a new row and returns `True`. `main()` collects every job for which this returns `True` into `new_jobs`, purely for the summary count — it does not otherwise change how the job is exported.
7. **Resume and referral loading.** `load_resumes(config)` reads whichever of the two configured resume files exist and are parseable, returning a `{filename: full_text}` dict (skipping unreadable files with a printed warning). `load_referrals(path)` reads the referral CSV into a `pandas.DataFrame`, or returns an empty DataFrame if the file is absent or unparsable.
8. **Scoring and referral matching.** For every qualified job (not just new ones), `score_job` and `match_referral` mutate the `Job` in place, setting `match_score`, `matching_skills`, `missing_skills`, `best_resume`, `referral_possible`, and `referral_contact`.
9. **Export.** `export_jobs(qualified_jobs, excel_path)` writes the workbook (see [§10 Input and output formats](#10-input-and-output-formats)) and returns the actual path used (which may differ from the configured path if the original file was locked).
10. **Summary.** `main()` prints raw/deduplicated/qualified/new-job counts and the final output path to the console.

## 5. How job-source data enters the application

Two independent ingestion paths converge into the same `Job` model:

1. **Broad search (JobSpy → LinkedIn).** `app/collectors/jobspy_collector.py` calls the third-party `scrape_jobs()` function from `python-jobspy`, which performs the actual scraping/HTTP work internally. The collector's job is purely translation: convert the returned `pandas.DataFrame` (one row per posting) into `Job` objects via `dataframe_to_jobs`, handling missing/NaN fields defensively (`safe_value`), preferring a direct apply URL over an aggregator redirect (`get_apply_url`), and combining city/state/country into a single location string (`build_location`).
2. **Direct company sources (Greenhouse / Lever / Ashby).** Each of these three collectors makes one unauthenticated `GET` request (30-second timeout) to a public, company-specific JSON API:
   - Greenhouse: `https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true` — HTML job descriptions are stripped to plain text via `BeautifulSoup`.
   - Lever: `https://api.lever.co/v0/postings/{site}?mode=json`.
   - Ashby: `https://api.ashbyhq.com/posting-api/job-board/{board_name}`.
   
   Each raises on a non-2xx response (`raise_for_status()`), which `safely_collect` in `main.py` catches and reports without stopping the run.

Both paths are read-only against external systems — the application never writes back to any job board.

## 6. How Texas analyst jobs are filtered, processed, and exported

See the detailed walkthrough in [§4 steps 4–9](#narrative-walkthrough) above. In summary, the pipeline is a strict linear reduction:

```
raw_jobs (broad + direct)
   → deduplicate_jobs()        [merge by (company, title, location), prefer direct URLs]
   → filter with keep_job()    [title keywords + location/remote + recency]
   → mark_seen() per job       [persist to SQLite; determine "new"]
   → score_job() per job       [resume similarity + skill overlap]
   → match_referral() per job  [company match against LinkedIn contacts]
   → export_jobs()             [sort by match_score, write .xlsx]
```

No job is ever dropped after the filtering step — every qualified job is scored, referral-checked, and exported, regardless of whether it is "new" or previously seen. The "new since last run" figure is informational only (console summary), not a filter on the exported workbook.

## 7. Configuration flow

```mermaid
flowchart LR
    A["config.yaml"] -->|"load_yaml()"| B["config dict in main()"]
    B -->|"search.*"| C["collect_broad_jobs()"]
    B -->|"direct_sources.registry_path"| D["load_yaml('sources.yaml')"]
    D --> E["collect_direct_jobs()"]
    B -->|"search.role_keywords,<br/>excluded_title_keywords,<br/>include_us_remote,<br/>max_age_hours"| F["keep_job()"]
    B -->|"files.*"| G["load_resumes(), load_referrals()"]
    B -->|"output.database_path"| H["connect()"]
    B -->|"output.excel_path"| I["export_jobs()"]
```

- `config.yaml` is loaded exactly once, at the start of `main()`, and passed by reference (as a plain `dict`) to every function that needs it — there is no configuration object/class, validation schema, or default-merging step. Missing required keys (e.g. `config["output"]["database_path"]`) will raise a `KeyError` at the point of use rather than at load time.
- `sources.yaml` is loaded conditionally and separately, only from within `collect_direct_jobs`, and only if `direct_sources.enabled` is `true`.
- There are no environment-variable overrides, command-line flags, or secrets/credentials involved in configuration — everything is driven by the two YAML files.

## 8. Error-handling and logging flow

- **Collector-level errors** (network failures, HTTP error statuses, timeouts, malformed JSON) are caught centrally by `safely_collect()` in `main.py`, which prints `"{label}: skipped — {ExceptionType}: {message}"` and returns an empty list, allowing the run to continue with all other sources.
- **Configuration errors**: a missing `config.yaml` raises `FileNotFoundError` and halts the run immediately (uncaught, at `load_yaml`). A missing `sources.yaml` is handled gracefully (checked with `Path.exists()` before loading, printing a message and returning `[]`).
- **Resume read errors** are caught per-file inside `load_resumes`, printing `"Resume skipped: {path} — {ExceptionType}: {message}"` and simply omitting that resume from scoring.
- **Referral CSV errors** are caught inside `load_referrals`, printing `"Referral file skipped — {ExceptionType}: {message}"` and falling back to an empty DataFrame (which causes every job's `referral_possible` to become `"Unknown"`).
- **Excel export errors**: only one specific failure mode is handled — `PermissionError` when the target file is open/locked, in which case `available()` in `excel_exporter.py` silently redirects the write to a timestamped filename. Other exceptions during export (e.g. disk full, invalid path) are not caught and will propagate, halting the run.
- **Logging mechanism**: all diagnostics are `print()` statements to standard output/console. **There is no structured logging, no log file, and no log levels** anywhere in the current codebase — this is true even though `.gitignore` contains a `logs/*.log` entry, which appears to be a placeholder/leftover with no corresponding implementation.

## 9. Dependencies between modules

```mermaid
flowchart TD
    main["app.main"] --> models["app.models"]
    main --> database["app.database"]
    main --> jobspy_c["app.collectors.jobspy_collector"]
    main --> greenhouse["app.collectors.greenhouse"]
    main --> lever["app.collectors.lever"]
    main --> ashby["app.collectors.ashby"]
    main --> job_filters["app.filters.job_filters"]
    main --> resume_matcher["app.matching.resume_matcher"]
    main --> referral_matcher["app.matching.referral_matcher"]
    main --> excel_exporter["app.exporters.excel_exporter"]

    jobspy_c --> models
    greenhouse --> models
    lever --> models
    ashby --> models
    database --> models
    resume_matcher --> models
    referral_matcher --> models
    excel_exporter --> models
```

- `app/models.py` (the `Job` dataclass) is the only module every other module depends on — it has zero internal dependencies itself.
- `app/main.py` is the only module that imports from more than one subpackage; every collector, filter, matcher, and exporter module is otherwise self-contained and does not import from its sibling subpackages.
- There are no circular imports and no shared mutable global state outside of the SQLite file and the Excel file themselves.

## 10. Input and output formats

### Inputs

| Input | Format | Consumed by |
|---|---|---|
| `config.yaml` | YAML | `app.main.load_yaml` |
| `sources.yaml` | YAML | `app.main.load_yaml` (conditionally) |
| LinkedIn search results | `pandas.DataFrame` returned by `python-jobspy`'s `scrape_jobs()` | `app.collectors.jobspy_collector.dataframe_to_jobs` |
| Greenhouse/Lever/Ashby API responses | JSON | Respective collector modules |
| `input/MasterResume.pdf` | PDF (parsed via PyMuPDF/`fitz`) | `app.matching.resume_matcher.read_pdf` |
| `input/Data Analyst_RN_Master.docx` | DOCX (parsed via `python-docx`) | `app.matching.resume_matcher.read_docx` |
| `input/linkedin_connections.csv` | CSV with header row (expects a company-like column and optionally a name-like column) | `app.matching.referral_matcher.load_referrals` |

### Internal representation

Every job, regardless of source, is normalized into the `Job` dataclass (`app/models.py`):

```python
@dataclass
class Job:
    source: str
    source_job_id: str
    title: str
    company: str
    location: str
    description: str
    apply_url: str
    posted_at: Optional[str] = None
    first_seen_at: Optional[str] = None
    work_type: Optional[str] = None
    employment_type: Optional[str] = None
    salary: Optional[str] = None
    match_score: Optional[float] = None
    matching_skills: Optional[str] = None
    missing_skills: Optional[str] = None
    best_resume: Optional[str] = None
    referral_possible: Optional[str] = None
    referral_contact: Optional[str] = None
```

### Outputs

| Output | Format | Produced by |
|---|---|---|
| `data/jobs.db` | SQLite, single table `jobs(source, source_job_id, title, company, location, apply_url, first_seen_at, last_seen_at)`, primary key `(source, source_job_id)` | `app.database` |
| `output/Texas_Analyst_Jobs.xlsx` | `.xlsx` workbook, two sheets: `"New Jobs"` (one row per qualified job, 16 columns, see `COLUMNS` in `excel_exporter.py`) and `"Run Summary"` (2-row metrics table) | `app.exporters.excel_exporter.export_jobs` |
| Console output | Plain text, line-oriented status/progress/summary messages | `print()` calls throughout `app/main.py` and the matching/collector modules |

## 11. Design decisions visible in the current implementation

- **Config-as-dict, not config-as-object.** `config.yaml` is loaded into a plain `dict` and passed around directly, rather than parsed into a typed configuration object or validated against a schema. This keeps the code simple but pushes all validation to run time (`KeyError`/`AttributeError` on malformed config), and offers no IDE autocompletion or static checking of config keys.
- **Fail-soft on individual sources, fail-hard on core config.** Every external data source (JobSpy searches, Greenhouse/Lever/Ashby boards, resume files, referral CSV) is wrapped in error handling so one bad source doesn't stop the run — but a missing `config.yaml` or a missing required key inside it is allowed to raise and halt, since the run cannot proceed meaningfully without it.
- **Deduplication favors "apply directly" over "apply via aggregator".** `is_direct_url` explicitly deprioritizes LinkedIn/Indeed/ZipRecruiter/Glassdoor/Google links in favor of a company's own careers page, reflecting a product decision that direct applications are preferable when both are available for the same posting.
- **"New since last run" is informational, not filtering.** The SQLite ledger in `data/jobs.db` never removes or hides previously-seen jobs from the export — every run re-exports every currently-qualified job, scored and referral-checked fresh, so the workbook is always a complete current snapshot rather than a diff.
- **Scoring blends semantic similarity and keyword overlap.** `resume_matcher.py` deliberately combines TF-IDF cosine similarity (65% weight) with a fixed-vocabulary skills-overlap ratio (35% weight) rather than relying on either alone — a pragmatic middle ground between purely statistical text similarity and purely keyword-based matching, without requiring an external ML model or API.
- **Two resumes, best-of-both scoring.** The system supports exactly two resume files (a general master resume and a role-specific one) and always reports whichever one scores higher per job (`best_resume`), rather than always preferring one or averaging both.
- **Referral matching is intentionally simple.** Company matching is a case-insensitive substring containment check, not fuzzy/alias matching — a conscious trade-off toward simplicity and zero external dependencies over completeness.
- **Excel export never fails on a locked file.** `available()` proactively tests writability before generating the workbook and falls back to a timestamped filename, prioritizing "the run always produces output" over "the run always overwrites the same file."
- **No abstraction layer over YAML.** Both `config.yaml` and `sources.yaml` are read with the same generic `load_yaml` helper and consumed as raw dicts/lists — there is no repository pattern, no ORM-like config layer, and no schema versioning.

## 12. Current technical limitations

- **Single supported broad-search site.** `app/collectors/jobspy_collector.py` hardcodes `SUPPORTED_SITES = ["linkedin"]` as its fallback and the project's `config.yaml` only lists `linkedin` under `jobspy.sites`; other JobSpy-supported sites are not exercised by this codebase today.
- **`hours_old` is accepted but not forwarded.** `collect_jobspy(search_term, location, hours_old, results_wanted, sites)` accepts `hours_old` as a parameter but never passes it into `scrape_jobs()`. The JobSpy/LinkedIn query is therefore not age-restricted at the source; `max_age_hours` only takes effect later, via the post-collection `is_recent()` filter.
- **`search.locations` is unused.** The key exists in `config.yaml` but no code path reads it; `collect_broad_jobs` hardcodes `location="Texas"` instead.
- **No retry/backoff.** All three direct-source collectors (`greenhouse.py`, `lever.py`, `ashby.py`) issue exactly one HTTP request per call, with a flat 30-second timeout and no retry logic.
- **No structured logging or persisted run history.** All operational output is transient console `print()` output; nothing is written to disk for later audit or debugging, despite a stale `logs/*.log` line in `.gitignore`.
- **No automated tests.** There is no test suite (unit or integration) anywhere in the repository as inspected.
- **No configuration validation/schema.** Malformed or incomplete YAML will surface as runtime `KeyError`/`AttributeError` exceptions rather than clear, up-front validation errors.
- **No incremental/partial run support.** Every run re-collects, re-filters, re-scores, and re-exports the full current result set; there is no way to resume a partially completed run or process a single source in isolation via the CLI.
- **No concurrency.** All collection calls (one per broad search term, one per direct-source entry) run sequentially in a single thread/process — a large `broad_search_terms` list or a large `sources.yaml` registry will scale run time roughly linearly.
- **Fixed, hardcoded skills vocabulary.** The `SKILLS` list in `resume_matcher.py` is a Python literal in source code, not user-configurable without a code change.
- **Referral matching column detection is best-effort.** `referral_matcher.py` looks for specific lowercase column name variants (e.g. `"company"`, `"company name"`, `"current company"`, `"organization"`); a CSV using a different header will silently produce `referral_possible = "Unknown"` for all jobs rather than an explicit warning about the unrecognized format.

## 13. Recommended future architecture improvements

These are suggestions based on the limitations above; none are implemented in the current codebase.

- **Introduce structured logging** (Python's `logging` module) with console + rotating file handlers writing to `logs/`, replacing the current `print()`-based diagnostics and making the existing `.gitignore` entry meaningful.
- **Add a lightweight configuration schema** (e.g. via `pydantic` or manual validation in `load_yaml`) to fail fast with clear error messages on malformed `config.yaml`/`sources.yaml`, instead of deep-stack `KeyError`s.
- **Add a test suite** covering filtering logic (`job_filters.py`), deduplication (`deduplicate_jobs`), and scoring (`resume_matcher.py`) with fixed inputs/expected outputs, plus collector tests using mocked HTTP responses (e.g. `responses` or `requests-mock`).
- **Add retry/backoff** (e.g. via `urllib3.util.Retry` or `tenacity`) to the direct-source collectors to better tolerate transient network issues without losing a whole source for the run.
- **Forward `hours_old` into `scrape_jobs()`** in `app/collectors/jobspy_collector.py` so broad searches are age-limited at the source rather than relying solely on the post-collection recency filter.
- **Resolve the unused `search.locations` key** — either wire it into `collect_broad_jobs` in place of the hardcoded `"Texas"` string, or remove it from `config.yaml` to avoid implying it has an effect.
- **Externalize the skills vocabulary** used in resume matching into `config.yaml`, so it can be tuned per role/industry without a code change.
- **Consider parallelizing collection** (e.g. `concurrent.futures.ThreadPoolExecutor`) across broad search terms and direct-source entries, since each call is I/O-bound and independent, to reduce total run time.
- **Add a CLI argument layer** (e.g. `argparse`) for common overrides (custom config path, dry-run mode, single-source run) without editing YAML.
- **Persist run history/metrics** (e.g. an additional SQLite table or the existing "Run Summary" sheet extended over time) to allow trend reporting across multiple runs, beyond the current single-run "Run Summary" sheet.
