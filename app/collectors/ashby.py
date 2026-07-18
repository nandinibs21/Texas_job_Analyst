import requests
from app.models import Job
def collect_ashby(board_name,company_name):
    r=requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{board_name}",timeout=30); r.raise_for_status()
    jobs=[]
    for item in r.json().get("jobs",[]):
        jobs.append(Job(source="ashby",source_job_id=str(item.get("id") or item.get("jobUrl")),title=item.get("title",""),company=company_name,location=item.get("location",""),description=item.get("descriptionPlain","") or item.get("descriptionHtml",""),apply_url=item.get("jobUrl",""),posted_at=item.get("publishedAt"),employment_type=item.get("employmentType")))
    return jobs
