import tempfile
import unittest
from pathlib import Path
import app
from smartfinds.agent import parse_instruction, normalize_product_url, process_candidates


class PromptAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = app.DB
        app.DB = Path(self.tmp.name) / "hub.sqlite3"
        app.dbopen().close()

    def tearDown(self):
        app.DB = self.old_db
        self.tmp.cleanup()

    def test_parses_count_budget_and_platforms(self):
        plan = parse_instruction("Find 12 new products under ₹1,000 for Instagram and Pinterest")
        self.assertEqual(plan["requested_count"], 12)
        self.assertEqual(plan["max_price_inr"], 1000)
        self.assertEqual(plan["platforms"], ["instagram", "pinterest"])
        self.assertFalse(plan["publishing_enabled"])
        self.assertFalse(plan["paid_services_allowed"])

    def test_defaults_and_caps_count(self):
        self.assertEqual(parse_instruction("find products")["requested_count"], 10)
        self.assertEqual(parse_instruction("find 500 products")["requested_count"], 100)

    def test_normalizes_tracking_parameters_and_trailing_slash(self):
        self.assertEqual(normalize_product_url("https://www.amazon.in/dp/ABC/?tag=x"),
                         "https://amazon.in/dp/abc")

    def test_import_skips_duplicate_url_and_title(self):
        candidates = [
            {"title":"Steel Bottle", "merchant":"amazon", "product_url":"https://amazon.in/dp/ABC",
             "image_url":"https://img.example/bottle.jpg"},
            {"title":"Steel Bottle", "merchant":"amazon", "product_url":"https://amazon.in/dp/XYZ",
             "image_url":"https://img.example/bottle2.jpg"},
            {"title":"Lunch Box", "merchant":"meesho", "product_url":"https://meesho.com/lunch",
             "image_url":"https://img.example/lunch.jpg"},
        ]
        result = process_candidates(app.DB, candidates)
        self.assertEqual(len(result["added"]), 2)
        self.assertEqual(len(result["skipped"]), 1)
        with app.dbopen() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM products").fetchone()[0], 2)

    def test_invalid_candidate_is_reported_not_fatal(self):
        result = process_candidates(app.DB, [{"title":"Broken"}])
        self.assertEqual(len(result["errors"]), 1)


if __name__ == "__main__":
    unittest.main()
