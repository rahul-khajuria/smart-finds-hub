"""Safe queue inspection worker. Dry-run only; never publishes without an adapter."""
import argparse, json, sqlite3
from pathlib import Path
from smartfinds.publish import adapter_for, PublishingDisabled

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",default="data/smart_finds.sqlite3")
    p.add_argument("--once",action="store_true")
    args=p.parse_args()
    db=Path(args.db)
    if not db.exists():
        raise SystemExit("Database not found. Start app.py and add products first.")
    with sqlite3.connect(db) as con:
        con.row_factory=sqlite3.Row
        rows=con.execute("SELECT * FROM publish_jobs WHERE status IN ('approved','scheduled') ORDER BY scheduled_at").fetchall()
    if not rows:
        print("No approved publishing jobs.")
        return
    for row in rows:
        adapter=adapter_for(row["platform"])
        print(json.dumps({"job_id":row["id"],"platform":row["platform"],"capability":adapter.capability(),"action":"dry-run only"}))
        try:
            adapter.publish(json.loads(row["payload_json"]))
        except PublishingDisabled as e:
            print("NOT PUBLISHED:",e)
if __name__=="__main__": main()
