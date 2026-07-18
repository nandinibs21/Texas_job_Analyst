import sqlite3
from pathlib import Path
from datetime import datetime, timezone
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (source TEXT NOT NULL, source_job_id TEXT NOT NULL, title TEXT, company TEXT, location TEXT, apply_url TEXT, first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL, PRIMARY KEY (source, source_job_id));
"""
def connect(db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    return conn
def mark_seen(conn, job):
    now = datetime.now(timezone.utc).isoformat()
    row = conn.execute("SELECT first_seen_at FROM jobs WHERE source=? AND source_job_id=?", (job.source, job.source_job_id)).fetchone()
    if row:
        conn.execute("UPDATE jobs SET title=?, company=?, location=?, apply_url=?, last_seen_at=? WHERE source=? AND source_job_id=?", (job.title, job.company, job.location, job.apply_url, now, job.source, job.source_job_id))
        job.first_seen_at = row[0]
        is_new = False
    else:
        conn.execute("INSERT INTO jobs(source,source_job_id,title,company,location,apply_url,first_seen_at,last_seen_at) VALUES(?,?,?,?,?,?,?,?)", (job.source,job.source_job_id,job.title,job.company,job.location,job.apply_url,now,now))
        job.first_seen_at = now
        is_new = True
    conn.commit()
    return is_new
