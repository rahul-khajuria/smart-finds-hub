#!/usr/bin/env python3
"""Publish one reviewed Meesho Reel and register its media ID to that product.

Requires a publicly reachable HTTPS video URL and Meta publishing permissions.
Live publishing is disabled unless SMARTFINDS_IG_PUBLISH_ENABLED=true.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from app import DB, dbopen, stamp
from smartfinds.instagram_publish import publish_reel_from_url


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--product-id",required=True)
    parser.add_argument("--video-url",required=True,help="Public HTTPS MP4 URL that Meta can fetch")
    parser.add_argument("--caption",default="",help="Optional reviewed caption; otherwise a safe Meesho caption is generated")
    parser.add_argument("--keyword",default="link")
    parser.add_argument("--no-feed",action="store_true",help="Publish to Reels tab only")
    args=parser.parse_args()
    if os.getenv("SMARTFINDS_IG_PUBLISH_ENABLED","").lower()!="true":
        parser.error("Set SMARTFINDS_IG_PUBLISH_ENABLED=true only after Meta publishing permissions are approved.")
    with dbopen() as db:
        product=db.execute("SELECT * FROM products WHERE id=?",(args.product_id,)).fetchone()
        if not product:
            parser.error("Product ID not found.")
        if product["merchant"]!="meesho" or product["affiliate_network"]!="meesho":
            parser.error("This publishing workflow currently supports Meesho products only.")
        if not product["affiliate_url"]:
            parser.error("This product has no Meesho affiliate URL.")
        if product["status"]!="approved":
            parser.error("Approve the product/content in the dashboard before publishing.")
        title=product["title"]
        caption=args.caption.strip() or (
            f"Check out this find: {title}. Please check the Meesho listing for current price, details and availability.\n\n"
            "Comment LINK and I'll send you the product link.\n\n"
            "Affiliate disclosure: I may earn a commission if you purchase through my link. #ad"
        )
    result=publish_reel_from_url(args.video_url,caption,share_to_feed=not args.no_feed)
    with dbopen() as db:
        db.execute("""INSERT INTO instagram_reels(media_id,product_id,keyword,status,created_at)
          VALUES(?,?,?,'active',?) ON CONFLICT(media_id) DO UPDATE SET
          product_id=excluded.product_id,keyword=excluded.keyword,status='active'""",
          (result["media_id"],args.product_id,args.keyword.lower(),stamp()))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
