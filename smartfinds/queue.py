"""SQLite-backed review/publishing queue primitives."""
import json, sqlite3
from datetime import datetime, timezone

def init_queue(db_path):
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS publish_jobs(
          id INTEGER PRIMARY KEY AUTOINCREMENT, product_id TEXT NOT NULL,
          platform TEXT NOT NULL, payload_json TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'needs_review',
          scheduled_at TEXT, external_id TEXT, permalink TEXT, last_error TEXT,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_publish_jobs_due ON publish_jobs(status,scheduled_at)")

def enqueue(db_path, product_id, platform, payload, scheduled_at=None):
    if platform not in {"website","facebook","instagram","pinterest"}:
        raise ValueError("Unsupported platform")
    now=datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as db:
        cur=db.execute("""INSERT INTO publish_jobs(product_id,platform,payload_json,status,scheduled_at,created_at,updated_at)
          VALUES(?,?,?,'needs_review',?,?,?)""",
          (product_id,platform,json.dumps(payload,ensure_ascii=False),scheduled_at,now,now))
        return cur.lastrowid

def review(db_path, job_id, approved):
    status="approved" if approved else "rejected"
    with sqlite3.connect(db_path) as db:
        cur=db.execute("UPDATE publish_jobs SET status=?,updated_at=? WHERE id=? AND status='needs_review'",
          (status,datetime.now(timezone.utc).isoformat(),job_id))
        if not cur.rowcount: raise ValueError("Job not found or no longer awaiting review")
