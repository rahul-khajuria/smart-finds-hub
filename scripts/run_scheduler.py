#!/usr/bin/env python3
"""Local schedule worker. Intentionally does not publish to social networks."""
import argparse
import time
import sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app


def process_due():
    now = datetime.now(timezone.utc).isoformat()
    with app.dbopen() as db:
        rows = db.execute(
            """SELECT id, platform, product_id FROM scheduled_posts
               WHERE status='scheduled' AND scheduled_at<=? ORDER BY scheduled_at""",
            (now,),
        ).fetchall()
        ready = []
        for row in rows:
            cur = db.execute(
                """UPDATE scheduled_posts SET status='ready_for_manual_publish',
                   attempts=attempts+1, updated_at=?
                   WHERE id=? AND status='scheduled'""",
                (app.stamp(), row["id"]),
            )
            if cur.rowcount:
                ready.append(dict(row))
    for job in ready:
        print(
            f"READY (NOT PUBLISHED): {job['platform']} product={job['product_id']} "
            f"schedule_id={job['id']}"
        )
    return len(ready)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true", help="Poll every 30 seconds.")
    args = parser.parse_args()
    app.dbopen().close()
    print("Smart Finds Hub scheduler: dry-run/manual handoff only. No social API calls.")
    while True:
        count = process_due()
        print(f"Processed {count} due job(s).")
        if not args.watch:
            break
        time.sleep(30)


if __name__ == "__main__":
    main()
