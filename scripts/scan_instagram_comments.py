#!/usr/bin/env python3
"""Poll comments on registered Instagram Reels and privately reply to Meesho link requests.

Run dry by default:
  python scripts/scan_instagram_comments.py
Send live replies only with:
  SMARTFINDS_IG_SEND_ENABLED=true python scripts/scan_instagram_comments.py --send
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import DB, dbopen
from smartfinds.instagram_comments import scan_registered_reel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--send", action="store_true", help="Actually send private replies (requires explicit env opt-in).")
    args = parser.parse_args()
    if args.send and os.getenv("SMARTFINDS_IG_SEND_ENABLED", "").lower() != "true":
        parser.error("--send also requires SMARTFINDS_IG_SEND_ENABLED=true.")
    with dbopen() as db:
        reels = db.execute("""SELECT media_id,product_id,keyword FROM instagram_reels WHERE status='active'""").fetchall()
    if not reels:
        print("No active Reels registered. Add a Reel ID from the dashboard after publishing.")
        return
    failed = False
    for reel in reels:
        try:
            result = scan_registered_reel(
                DB, reel["media_id"], reel["product_id"],
                keywords=[reel["keyword"]], dry_run=not args.send,
            )
            print(json.dumps(result, ensure_ascii=False))
        except Exception as exc:
            failed = True
            print(json.dumps({"media_id": reel["media_id"], "error": str(exc)}), file=sys.stderr)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
