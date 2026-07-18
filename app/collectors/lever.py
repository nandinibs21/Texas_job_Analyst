import requests
from app.models import Job
def collect_lever(site,company_name):
    r=requests.get(f"https://api.lever.co/v0/postings/{site}?mode=json",timeout=30); r.raise_for_status()
    jobs=[]
    for item in r.json():
        c=item.get("categories") or {}
        jobs.append(Job(source="lever",source_job_id=str(item.get("id")),title=item.get("text",""),company=company_name,location=c.get("location",""),description=item.get("descriptionPlain",""),apply_url=item.get("hostedUrl",""),employment_type=c.get("commitment")))
    return jobs
