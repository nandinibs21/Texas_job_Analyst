from __future__ import annotations

from datetime import date, datetime
from typing import Iterable

import pandas as pd
from jobspy import scrape_jobs

from app.models import Job


SUPPORTED_SITES = [
    "linkedin",
]


def safe_value(value) -> str:
    if value is None:
        return ""

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass

    return str(value).strip()


def get_apply_url(row: pd.Series) -> str:
    direct_url = safe_value(
        row.get("job_url_direct")
    )

    if direct_url:
        return direct_url

    return safe_value(
        row.get("job_url")
    )


def get_posted_at(
    row: pd.Series,
) -> str | None:
    value = row.get("date_posted")

    if value is None:
        return None

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    text = safe_value(value)

    return text or None


def build_location(row: pd.Series) -> str:
    city = safe_value(row.get("city"))
    state = safe_value(row.get("state"))
    country = safe_value(row.get("country"))

    parts = [
        value
        for value in [city, state, country]
        if value
    ]

    if parts:
        return ", ".join(parts)

    return safe_value(
        row.get("location")
    )


def build_salary(row: pd.Series) -> str:
    minimum = safe_value(
        row.get("min_amount")
    )

    maximum = safe_value(
        row.get("max_amount")
    )

    interval = safe_value(
        row.get("interval")
    )

    values = [
        value
        for value in [minimum, maximum]
        if value
    ]

    salary = " - ".join(values)

    if salary and interval:
        salary = f"{salary} {interval}"

    return salary


def dataframe_to_jobs(
    dataframe: pd.DataFrame,
) -> list[Job]:
    jobs: list[Job] = []

    if dataframe is None:
        return jobs

    if dataframe.empty:
        return jobs

    for index, row in dataframe.iterrows():
        source = (
            safe_value(row.get("site"))
            or "linkedin"
        )

        source_job_id = (
            safe_value(row.get("id"))
            or safe_value(row.get("job_url"))
            or f"{source}-{index}"
        )

        is_remote = row.get("is_remote")

        work_type = (
            "Remote"
            if bool(is_remote)
            else ""
        )

        job = Job(
            source=source,
            source_job_id=source_job_id,
            title=safe_value(
                row.get("title")
            ),
            company=safe_value(
                row.get("company")
            ),
            location=build_location(row),
            description=safe_value(
                row.get("description")
            ),
            apply_url=get_apply_url(row),
            posted_at=get_posted_at(row),
            work_type=work_type,
            employment_type=safe_value(
                row.get("job_type")
            ),
            salary=build_salary(row),
        )

        jobs.append(job)

    return jobs


def collect_jobspy(
    search_term: str,
    location: str,
    hours_old: int = 24,
    results_wanted: int = 25,
    sites: Iterable[str] | None = None,
) -> list[Job]:
    selected_sites = list(
        sites or SUPPORTED_SITES
    )

    dataframe = scrape_jobs(
        site_name=selected_sites,
        search_term=search_term,
        location=location,
        results_wanted=results_wanted,
    )

    return dataframe_to_jobs(dataframe)

