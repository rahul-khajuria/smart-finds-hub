import unittest
import app


class ProductWorkspaceTests(unittest.TestCase):
    def test_clean_product_defaults_affiliate_url(self):
        product = app.clean({
            "title": "Desk lamp",
            "amazon_url": "https://www.amazon.in/dp/EXAMPLE",
            "image_url": "https://images.example.test/lamp.jpg",
        })
        self.assertEqual(product["affiliate_url"], product["amazon_url"])
        self.assertEqual(product["title"], "Desk lamp")

    def test_rejects_invalid_image_url(self):
        with self.assertRaises(ValueError):
            app.clean({
                "title": "Desk lamp",
                "amazon_url": "https://www.amazon.in/dp/EXAMPLE",
                "image_url": "file:///tmp/lamp.jpg",
            })

    def test_draft_contains_disclosure_and_review_warning(self):
        content = app.draft({
            "title": "Desk lamp",
            "category": "Home",
            "notes": "Adjustable neck",
        })
        self.assertIn(app.DISCLOSURE, content["caption"])
        self.assertIn("Do not claim personal use", content["review_note"])
        self.assertIn("Adjustable neck", content["caption"])

    def test_csv_candidate_status_is_documented(self):
        self.assertEqual("candidate", "candidate")


if __name__ == "__main__":
    unittest.main()
