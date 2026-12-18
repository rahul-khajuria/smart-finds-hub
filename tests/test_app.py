import tempfile
import unittest
from pathlib import Path
import app


class ProductWorkspaceTests(unittest.TestCase):
    def test_amazon_product_requires_real_affiliate_link(self):
        with self.assertRaisesRegex(ValueError, "affiliate URL"):
            app.clean({
                "title": "Desk lamp", "merchant": "amazon",
                "product_url": "https://www.amazon.in/dp/EXAMPLE",
                "image_url": "https://images.example.test/lamp.jpg",
            })

    def test_meesho_product_is_supported_without_amazon_url(self):
        product = app.clean({
            "title": "Storage box", "merchant": "meesho",
            "product_url": "https://www.meesho.com/example",
            "affiliate_network": "meesho",
            "affiliate_url": "https://affiliate.example.test/ref/123",
            "image_url": "https://images.example.test/box.jpg",
        })
        self.assertEqual(product["merchant"], "meesho")
        self.assertEqual(product["amazon_url"], "")
        self.assertEqual(product["product_url"], "https://www.meesho.com/example")

    def test_no_affiliate_link_can_be_saved_but_is_flagged(self):
        product = app.clean({
            "title": "Desk lamp", "merchant": "other",
            "product_url": "https://shop.example.test/lamp",
            "affiliate_network": "none",
            "image_url": "https://images.example.test/lamp.jpg",
        })
        content = app.draft(product)
        self.assertTrue(content["publishing_blocked"])
        self.assertIn("No affiliate link", content["disclosure"])

    def test_generated_copy_has_three_platform_variants_and_disclosure(self):
        product = app.clean({
            "title": "Desk lamp", "merchant": "amazon",
            "product_url": "https://www.amazon.in/dp/EXAMPLE",
            "affiliate_url": "https://amzn.to/example",
            "image_url": "https://images.example.test/lamp.jpg",
            "category": "Home",
            "notes": "Adjustable neck",
        })
        content = app.draft(product)
        self.assertEqual(set(content["social"]), {"instagram", "facebook", "pinterest"})
        self.assertIn("As an Amazon Associate I earn from qualifying purchases.", content["social"]["instagram"]["caption"])
        self.assertIn("#ad", content["social"]["instagram"]["caption"])
        self.assertIn("Adjustable neck", content["social"]["facebook"]["caption"])
        self.assertFalse(content["publishing_blocked"])

    def test_rejects_invalid_image_url(self):
        with self.assertRaises(ValueError):
            app.clean({
                "title": "Desk lamp", "merchant": "amazon",
                "product_url": "https://www.amazon.in/dp/EXAMPLE",
                "affiliate_url": "https://amzn.to/example",
                "image_url": "file:///tmp/lamp.jpg",
            })

    def test_existing_database_gets_backward_compatible_columns(self):
        old_db = app.DB
        try:
            with tempfile.TemporaryDirectory() as tmp:
                app.DB = Path(tmp) / "old.sqlite3"
                import sqlite3
                with sqlite3.connect(app.DB) as db:
                    db.execute("""CREATE TABLE products(
                      id TEXT PRIMARY KEY,title TEXT NOT NULL,amazon_url TEXT NOT NULL,
                      affiliate_url TEXT NOT NULL,image_url TEXT NOT NULL,category TEXT DEFAULT '',
                      notes TEXT DEFAULT '',source TEXT DEFAULT 'manual',status TEXT DEFAULT 'draft',
                      content_json TEXT DEFAULT '{}',created_at TEXT NOT NULL,updated_at TEXT NOT NULL)""")
                    db.execute("""INSERT INTO products(id,title,amazon_url,affiliate_url,image_url,created_at,updated_at)
                      VALUES('legacy','Old item','https://amazon.in/p','https://amzn.to/p','https://img.test/p','now','now')""")
                with app.dbopen() as db:
                    row = db.execute("SELECT merchant,product_url FROM products WHERE id='legacy'").fetchone()
                self.assertEqual(row["merchant"], "amazon")
                self.assertEqual(row["product_url"], "https://amazon.in/p")
        finally:
            app.DB = old_db


    def test_flipkart_product_uses_its_own_affiliate_network(self):
        product = app.clean({
            "title": "Travel bottle", "merchant": "flipkart",
            "product_url": "https://www.flipkart.com/example",
            "affiliate_url": "https://affiliate.example.test/flipkart/ref",
            "image_url": "https://images.example.test/bottle.jpg",
        })
        self.assertEqual(product["merchant"], "flipkart")
        self.assertEqual(product["affiliate_network"], "flipkart")
        self.assertEqual(product["amazon_url"], "")
        content = app.draft(product)
        self.assertIn("Flipkart affiliate link", content["disclosure"])
        self.assertFalse(content["publishing_blocked"])

    def test_rejects_cross_merchant_affiliate_network(self):
        with self.assertRaisesRegex(ValueError, "must match"):
            app.clean({
                "title": "Wrong network", "merchant": "flipkart",
                "product_url": "https://www.flipkart.com/example",
                "affiliate_network": "amazon",
                "affiliate_url": "https://amzn.to/example",
                "image_url": "https://images.example.test/item.jpg",
            })

if __name__ == "__main__":
    unittest.main()
