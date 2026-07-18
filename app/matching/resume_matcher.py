from pathlib import Path
import fitz
from docx import Document
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
SKILLS=["sql","python","power bi","tableau","excel","azure","aws","snowflake","databricks","pyspark","ssrs","ssis","azure data factory","microsoft fabric","dax","power query","etl","elt","data modeling","business intelligence","requirements gathering","jira","agile","stakeholder","healthcare","insurance","financial services"]
def read_pdf(path):
    d=fitz.open(path); return "\n".join(p.get_text() for p in d)
def read_docx(path):
    d=Document(path); return "\n".join(p.text for p in d.paragraphs)
def load_resumes(config):
    out={}
    for key,reader in [("master_resume_pdf",read_pdf),("data_analyst_resume_docx",read_docx)]:
        p=Path(config["files"][key])
        if p.exists():
            try:
                t=reader(str(p)).strip()
                if t: out[p.name]=t
            except Exception as e: print(f"Resume skipped: {p} — {type(e).__name__}: {e}")
    return out
def skills(text):
    v=(text or "").lower(); return {s for s in SKILLS if s in v}
def score_job(job,resumes):
    if not resumes:
        job.match_score=0; job.best_resume="No readable resume found"; return job
    jt=f"{job.title}\n{job.description}"; js=skills(jt); best=(-1,None,set())
    for name,rt in resumes.items():
        m=TfidfVectorizer(stop_words="english",max_features=15000,ngram_range=(1,2)).fit_transform([rt,jt])
        sem=float(cosine_similarity(m[0:1],m[1:2])[0][0]*100); rs=skills(rt); skill=(len(js&rs)/max(len(js),1))*100; final=.65*sem+.35*skill
        if final>best[0]: best=(final,name,rs)
    job.match_score=round(best[0],1); job.best_resume=best[1]; job.matching_skills=", ".join(sorted(js&best[2])); job.missing_skills=", ".join(sorted(js-best[2])); return job
