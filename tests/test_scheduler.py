import tempfile
import unittest
from pathlib import Path
import app
from scripts.run_scheduler import process_due


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = app.DB
        app.DB = Path(self.tmp.name) / "schedule.sqlite3"
        app.dbopen().close()
        now = app.stamp()
        with app.dbopen() as db:
            db.execute(
                """INSERT INTO products
                   (id,title,amazon_url,affiliate_url,image_url,category,notes,source,status,
                    content_json,created_at,updated_at,merchant,product_url,affiliate_network)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                ("p1", "Test product", "https://amazon.in/p", "https://amzn.to/p",
                 "https://img.test/p.jpg", "", "", "test", "approved", "{}", now, now,
                 "amazon", "https://amazon.in/p", "amazon"),
            )
            db.execute(
                """INSERT INTO scheduled_posts
                   (id,product_id,platform,scheduled_at,status,attempts,last_error,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                ("s1", "p1", "instagram", "2000-01-01T00:00:00+00:00",
                 "scheduled", 0, "", now, now),
            )

    def tearDown(self):
        app.DB = self.old_db
        self.tmp.cleanup()

    def test_due_job_becomes_manual_ready_not_published(self):
        self.assertEqual(process_due(), 1)
        with app.dbopen() as db:
            row = db.execute("SELECT status,attempts FROM scheduled_posts WHERE id='s1'").fetchone()
        self.assertEqual(row["status"], "ready_for_manual_publish")
        self.assertEqual(row["attempts"], 1)

    def test_worker_is_idempotent(self):
        self.assertEqual(process_due(), 1)
        self.assertEqual(process_due(), 0)


if __name__ == "__main__":
    unittest.main()
