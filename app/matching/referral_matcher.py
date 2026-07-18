from pathlib import Path
import pandas as pd
def load_referrals(path):
    p=Path(path)
    if not p.exists(): return pd.DataFrame()
    try: return pd.read_csv(p)
    except Exception as e: print(f"Referral file skipped — {type(e).__name__}: {e}"); return pd.DataFrame()
def match_referral(job,df):
    if df.empty: job.referral_possible="Unknown"; return job
    cols={c.lower().strip():c for c in df.columns}; cc=next((cols[x] for x in ["company","company name","current company","organization"] if x in cols),None); nc=next((cols[x] for x in ["name","full name","first name"] if x in cols),None)
    if not cc: job.referral_possible="Unknown"; return job
    company=(job.company or "").strip().lower(); matches=df[df[cc].fillna("").astype(str).str.lower().str.contains(company,regex=False)] if company else df.iloc[0:0]
    if matches.empty: job.referral_possible="No match"
    else:
        job.referral_possible="Possible"
        if nc: job.referral_contact=str(matches.iloc[0][nc])
    return job
