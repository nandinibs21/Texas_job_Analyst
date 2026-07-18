import requests
from bs4 import BeautifulSoup
from app.models import Job
def collect_greenhouse(board_token, company_name):
    url=f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
    r=requests.get(url,timeout=30); r.raise_for_status()
    jobs=[]
    for item in r.json().get("jobs",[]):
        jobs.append(Job(source="greenhouse",source_job_id=str(item.get("id")),title=item.get("title",""),company=company_name,location=(item.get("location") or {}).get("name",""),description=BeautifulSoup(item.get("content", ""),"html.parser").get_text(" ",strip=True),apply_url=item.get("absolute_url",""),posted_at=item.get("updated_at")))
    return jobs
