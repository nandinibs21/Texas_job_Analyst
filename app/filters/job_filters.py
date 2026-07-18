from datetime import datetime, timezone, timedelta
def normalize(text): return " ".join((text or "").lower().split())
def title_matches(title,roles,excluded):
    v=normalize(title)
    return not any(normalize(x) in v for x in excluded) and any(normalize(x) in v for x in roles)
def location_matches(location,work_type,include_remote):
    v=normalize(location); w=normalize(work_type)
    texas=any(x in v for x in ["texas",", tx"," tx,","tx, united states"])
    remote=any(x in v or x in w for x in ["remote","united states remote","remote united states","us remote","remote us"])
    return texas or (include_remote and remote)
def is_recent(job,hours):
    if not job.posted_at: return True
    try:
        posted=datetime.fromisoformat(str(job.posted_at).replace("Z","+00:00"))
        if posted.tzinfo is None: posted=posted.replace(tzinfo=timezone.utc)
        return posted >= datetime.now(timezone.utc)-timedelta(hours=hours)
    except Exception: return True
def keep_job(job,config):
    s=config["search"]
    return title_matches(job.title,s["role_keywords"],s["excluded_title_keywords"]) and location_matches(job.location,job.work_type or "",s.get("include_us_remote",True)) and is_recent(job,s["max_age_hours"])
