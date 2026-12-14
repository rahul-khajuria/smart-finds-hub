"Durable, approval-gated publishing schedule primitives."
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

PLATFORMS = {"instagram", "facebook", "pinterest"}

def _now(): return datetime.now(timezone.utc)

def _iso(value):
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None: raise ValueError("scheduled_at must include a timezone.")
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")

def init_schedule(db_path):
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS scheduled_posts (
          id INTEGER PRIMARY KEY AUTOINCREMENT, product_id TEXT NOT NULL, platform TEXT NOT NULL,
          scheduled_at TEXT NOT NULL, payload_json TEXT NOT NULL, status TEXT NOT NULL DEFAULT "scheduled",
          attempts INTEGER NOT NULL DEFAULT 0, lease_until TEXT, external_id TEXT, permalink TEXT,
          last_error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_scheduled_posts_due ON scheduled_posts(status, scheduled_at, lease_until)")

def schedule_post(db_path, product_id, platform, scheduled_at, payload, *, approved, affiliate_url):
    if not approved: raise ValueError("Approve the product/content before scheduling.")
    if not affiliate_url: raise ValueError("A verified affiliate URL is required before scheduling.")
    if platform not in PLATFORMS: raise ValueError("Unsupported publishing platform.")
    due = _iso(scheduled_at)
    if datetime.fromisoformat(due) <= _now(): raise ValueError("scheduled_at must be in the future.")
    if not isinstance(payload, dict): raise ValueError("payload must be an object.")
    now = _now().isoformat(timespec="seconds")
    init_schedule(db_path)
    with sqlite3.connect(db_path) as db:
        cur = db.execute("""INSERT INTO scheduled_posts(product_id,platform,scheduled_at,payload_json,status,created_at,updated_at)
          VALUES(?,?,?,?,"scheduled",?,?)""", (str(product_id),platform,due,json.dumps(payload,ensure_ascii=False),now,now))
        return cur.lastrowid

def claim_due(db_path, *, now=None, lease_minutes=10, limit=10):
    instant = now or _now()
    if instant.tzinfo is None: raise ValueError("now must be timezone-aware.")
    current = instant.astimezone(timezone.utc)
    now_text = current.isoformat(timespec="seconds")
    lease = (current + timedelta(minutes=max(1,min(int(lease_minutes),60)))).isoformat(timespec="seconds")
    init_schedule(db_path)
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute("""SELECT id FROM scheduled_posts WHERE scheduled_at <= ?
          AND status IN ("scheduled","retry") AND (lease_until IS NULL OR lease_until < ?)
          ORDER BY scheduled_at,id LIMIT ?""",(now_text,now_text,max(1,min(int(limit),100)))).fetchall()
        ids = [r["id"] for r in rows]
        if not ids: return []
        marks = ",".join("?" for _ in ids)
        db.execute(f"UPDATE scheduled_posts SET status=\"processing\",lease_until=?,attempts=attempts+1,updated_at=? WHERE id IN ({marks})",[lease,now_text,*ids])
        result=[]
        for row in db.execute(f"SELECT * FROM scheduled_posts WHERE id IN ({marks}) ORDER BY scheduled_at,id",ids).fetchall():
            item=dict(row); item["payload"]=json.loads(item.pop("payload_json")); result.append(item)
        return result

def mark_published(db_path, job_id, external_id, permalink):
    if not external_id or not permalink or urlparse(permalink).scheme != "https":
        raise ValueError("A confirmed external ID and HTTPS permalink are required.")
    with sqlite3.connect(db_path) as db:
        cur=db.execute("""UPDATE scheduled_posts SET status="published",external_id=?,permalink=?,lease_until=NULL,last_error=NULL,updated_at=?
          WHERE id=? AND status="processing" """,(str(external_id),permalink,_now().isoformat(timespec="seconds"),int(job_id)))
        if not cur.rowcount: raise ValueError("Job is not currently leased for processing.")

def mark_failed(db_path, job_id, error, *, retry=True):
    with sqlite3.connect(db_path) as db:
        cur=db.execute("""UPDATE scheduled_posts SET status=?,lease_until=NULL,last_error=?,updated_at=?
          WHERE id=? AND status="processing" """,("retry" if retry else "failed",str(error)[:1000],_now().isoformat(timespec="seconds"),int(job_id)))
        if not cur.rowcount: raise ValueError("Job is not currently leased for processing.")
