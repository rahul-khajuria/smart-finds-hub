"""First-party click tracking primitives; does not claim Amazon conversion attribution."""
import sqlite3
from datetime import datetime, timezone

def init_analytics(db_path):
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS outbound_clicks(
          id INTEGER PRIMARY KEY AUTOINCREMENT, product_id TEXT NOT NULL,
          destination TEXT NOT NULL, referrer TEXT, clicked_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_click_product ON outbound_clicks(product_id,clicked_at)")

def record_click(db_path, product_id, destination, referrer=""):
    with sqlite3.connect(db_path) as db:
        db.execute("INSERT INTO outbound_clicks(product_id,destination,referrer,clicked_at) VALUES(?,?,?,?)",
          (product_id,destination[:2000],referrer[:1000],datetime.now(timezone.utc).isoformat()))

def summary(db_path):
    with sqlite3.connect(db_path) as db:
        return db.execute("""SELECT product_id,COUNT(*) AS clicks,MAX(clicked_at) AS last_click
          FROM outbound_clicks GROUP BY product_id ORDER BY clicks DESC""").fetchall()
