from datetime import datetime
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
COLUMNS=["title","company","location","work_type","employment_type","salary","posted_at","first_seen_at","match_score","matching_skills","missing_skills","best_resume","referral_possible","referral_contact","apply_url","source"]
def available(path):
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists(): return str(p)
    try:
        with open(p,"a"): pass
        return str(p)
    except PermissionError:
        return str(p.with_name(f"{p.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{p.suffix}"))
def export_jobs(jobs,output_path):
    output_path=available(output_path); df=pd.DataFrame([j.to_dict() for j in jobs])
    if df.empty: df=pd.DataFrame(columns=COLUMNS)
    else:
        for c in COLUMNS:
            if c not in df.columns: df[c]=None
        df=df[COLUMNS].sort_values("match_score",ascending=False,na_position="last")
    with pd.ExcelWriter(output_path,engine="openpyxl") as w:
        df.to_excel(w,sheet_name="New Jobs",index=False)
        pd.DataFrame([{"Metric":"Jobs exported","Value":len(df)},{"Metric":"Generated at","Value":datetime.now().isoformat(timespec="seconds")}]).to_excel(w,sheet_name="Run Summary",index=False)
    wb=load_workbook(output_path); ws=wb["New Jobs"]; fill=PatternFill("solid",fgColor="FFF200")
    for c in ws[1]: c.fill=fill; c.font=Font(bold=True); c.alignment=Alignment(horizontal="center")
    u=COLUMNS.index("apply_url")+1
    for r in range(2,ws.max_row+1):
        c=ws.cell(r,u)
        if c.value: c.hyperlink=str(c.value); c.style="Hyperlink"
    for i,n in enumerate(COLUMNS,1):
        width=60 if n=="apply_url" else 45 if n in {"matching_skills","missing_skills"} else 30 if n in {"title","company","location"} else max(len(n)+2,14)
        ws.column_dimensions[get_column_letter(i)].width=width
    ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions; wb.save(output_path); print(f"Excel saved successfully: {output_path}"); return output_path
