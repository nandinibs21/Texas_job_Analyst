from pathlib import Path

import yaml

from app.collectors.ashby import collect_ashby
from app.collectors.greenhouse import collect_greenhouse
from app.collectors.jobspy_collector import collect_jobspy
from app.collectors.lever import collect_lever
from app.database import connect, mark_seen
from app.exporters.excel_exporter import export_jobs
from app.filters.job_filters import keep_job
from app.matching.referral_matcher import load_referrals, match_referral
from app.matching.resume_matcher import load_resumes, score_job


def load_yaml(path: str) -> dict:
    file_path = Path(path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {file_path}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def safely_collect(
    label: str,
    collector_function,
    *args,
    **kwargs,
) -> list:
    try:
        jobs = collector_function(*args, **kwargs)

        print(
            f"{label}: collected {len(jobs)} jobs"
        )

        return jobs

    except Exception as error:
        print(
            f"{label}: skipped — "
            f"{type(error).__name__}: {error}"
        )

        return []


def collect_broad_jobs(config: dict) -> list:
    search_config = config.get("search", {})
    jobspy_config = config.get("jobspy", {})

    print()
    print("JobSpy enabled:", jobspy_config.get("enabled"))
    print("JobSpy sites:", jobspy_config.get("sites"))
    print(
        "Broad search terms:",
        search_config.get("broad_search_terms"),
    )
    print()

    if not jobspy_config.get("enabled", False):
        print("JobSpy broad search is disabled.")
        return []

    search_terms = search_config.get(
        "broad_search_terms",
        [],
    )

    if not search_terms:
        print("No broad search terms were found.")
        return []

    sites = jobspy_config.get("sites", [])

    if not sites:
        print("No JobSpy sites were configured.")
        return []

    collected = []

    for search_term in search_terms:
        jobs = safely_collect(
            f"Broad search - {search_term}",
            collect_jobspy,
            search_term=search_term,
            location="Texas",
            hours_old=search_config.get(
                "max_age_hours",
                24,
            ),
            results_wanted=search_config.get(
                "results_per_search",
                25,
            ),
            sites=sites,
        )

        collected.extend(jobs)

    return collected


def collect_direct_jobs(config: dict) -> list:
    direct_config = config.get(
        "direct_sources",
        {},
    )

    if not direct_config.get("enabled", False):
        print("Direct sources are disabled.")
        return []

    registry_path = direct_config.get(
        "registry_path",
        "sources.yaml",
    )

    if not Path(registry_path).exists():
        print(
            f"Direct-source registry not found: "
            f"{registry_path}"
        )
        return []

    registry = load_yaml(registry_path)
    collected = []

    for item in registry.get(
        "greenhouse_boards",
        [],
    ):
        if not item.get("enabled", True):
            continue

        collected.extend(
            safely_collect(
                f"Greenhouse - {item['company']}",
                collect_greenhouse,
                item["board_token"],
                item["company"],
            )
        )

    for item in registry.get(
        "lever_sites",
        [],
    ):
        if not item.get("enabled", True):
            continue

        collected.extend(
            safely_collect(
                f"Lever - {item['company']}",
                collect_lever,
                item["site"],
                item["company"],
            )
        )

    for item in registry.get(
        "ashby_boards",
        [],
    ):
        if not item.get("enabled", True):
            continue

        collected.extend(
            safely_collect(
                f"Ashby - {item['company']}",
                collect_ashby,
                item["board_name"],
                item["company"],
            )
        )

    return collected


def job_identity(job) -> tuple:
    return (
        (job.company or "").strip().lower(),
        (job.title or "").strip().lower(),
        (job.location or "").strip().lower(),
    )


def is_direct_url(url: str) -> bool:
    value = (url or "").lower()

    aggregator_domains = [
        "linkedin.com",
        "indeed.com",
        "ziprecruiter.com",
        "glassdoor.com",
        "google.com",
    ]

    return not any(
        domain in value
        for domain in aggregator_domains
    )


def deduplicate_jobs(jobs: list) -> list:
    unique_jobs = {}

    for job in jobs:
        identity = job_identity(job)

        if not any(identity):
            continue

        existing_job = unique_jobs.get(identity)

        if existing_job is None:
            unique_jobs[identity] = job
            continue

        if (
            is_direct_url(job.apply_url)
            and not is_direct_url(
                existing_job.apply_url
            )
        ):
            unique_jobs[identity] = job

    return list(unique_jobs.values())


def main():
    config = load_yaml("config.yaml")

    print("=" * 60)
    print("Starting broad job-board searches")
    print("=" * 60)

    broad_jobs = collect_broad_jobs(config)

    print()
    print(
        f"Broad-search jobs collected: "
        f"{len(broad_jobs)}"
    )

    print()
    print("=" * 60)
    print("Starting direct-source searches")
    print("=" * 60)

    direct_jobs = collect_direct_jobs(config)

    print()
    print(
        f"Direct-source jobs collected: "
        f"{len(direct_jobs)}"
    )

    raw_jobs = broad_jobs + direct_jobs

    unique_jobs = deduplicate_jobs(raw_jobs)

    qualified_jobs = [
        job
        for job in unique_jobs
        if keep_job(job, config)
    ]

    connection = connect(
        config["output"]["database_path"]
    )

    new_jobs = []

    for job in qualified_jobs:
        if mark_seen(connection, job):
            new_jobs.append(job)

    resumes = load_resumes(config)

    referrals = load_referrals(
        config["files"]["referrals_csv"]
    )

    for job in qualified_jobs:
        score_job(job, resumes)
        match_referral(job, referrals)

    actual_output_path = export_jobs(
        qualified_jobs,
        config["output"]["excel_path"],
    )

    print()
    print("=" * 60)
    print(f"Raw jobs collected: {len(raw_jobs)}")
    print(
        "After cross-portal deduplication: "
        f"{len(unique_jobs)}"
    )
    print(
        "Qualified Texas/remote analyst jobs: "
        f"{len(qualified_jobs)}"
    )
    print(
        f"New since last run: {len(new_jobs)}"
    )
    print(f"Excel: {actual_output_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()