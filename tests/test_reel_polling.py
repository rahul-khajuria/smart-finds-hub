import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
from smartfinds.instagram_comments import scan_registered_reel


class ReelPollingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = app.DB
        app.DB = Path(self.tmp.name) / "workspace.sqlite3"
        with app.dbopen() as db:
            p = app.clean({
                "title": "Storage rack",
                "merchant": "meesho",
                "product_url": "https://www.meesho.com/item",
                "affiliate_network": "meesho",
                "affiliate_url": "https://affiliate.example.test/meesho",
                "image_url": "https://images.example.test/rack.jpg",
            })
            self.product_id = "meesho-product-1"
            db.execute("""INSERT INTO products(
                id,title,amazon_url,affiliate_url,image_url,category,notes,source,status,
                content_json,created_at,updated_at,merchant,product_url,affiliate_network
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(
                self.product_id,p["title"],p["amazon_url"],p["affiliate_url"],p["image_url"],
                p["category"],p["notes"],"test","approved","{}","now","now",p["merchant"],
                p["product_url"],p["affiliate_network"]))
    def tearDown(self):
        app.DB = self.old_db
        self.tmp.cleanup()

    @patch("smartfinds.instagram_comments.fetch_media_comments")
    def test_dry_run_matches_link_comment_without_sending_or_claiming(self, fetch):
        fetch.return_value = [{
            "comment_id":"comment-1","media_id":"reel-1","text":"LINK please",
            "username":"viewer","timestamp":"2026-12-14T08:00:00+00:00"
        }]
        result=scan_registered_reel(app.DB,"reel-1",self.product_id,keywords=["link"],dry_run=True)
        self.assertEqual(result["matches"][0]["status"],"dry_run_match")
        import sqlite3
        with sqlite3.connect(app.DB) as db:
            row=db.execute("SELECT COUNT(*) FROM instagram_comment_replies").fetchone()
        self.assertEqual(row[0],0)

    def test_scanner_rejects_non_meesho_product(self):
        with app.dbopen() as db:
            db.execute("UPDATE products SET merchant='amazon',affiliate_network='amazon' WHERE id=?",(self.product_id,))
        with self.assertRaisesRegex(ValueError,"Meesho products only"):
            scan_registered_reel(app.DB,"reel-1",self.product_id,dry_run=True)


if __name__ == "__main__":
    unittest.main()
