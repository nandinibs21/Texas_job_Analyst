from dataclasses import dataclass, asdict
from typing import Optional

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
    def to_dict(self): return asdict(self)
