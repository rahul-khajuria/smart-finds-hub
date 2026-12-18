import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
import app


class ApiWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = app.DB
        app.DB = Path(self.tmp.name) / "api.sqlite3"
        app.dbopen().close()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:" + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        app.DB = self.old_db
        self.tmp.cleanup()

    def post(self, path, data):
        req = Request(self.base + path, data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req) as response:
            return json.loads(response.read())

    def test_official_report_import_is_idempotent_and_merchant_scoped(self):
        csv_data = (
            "merchant,report_date,clicks,orders,commission_inr\n"
            "flipkart,2026-12-01,20,2,35.50\n"
        )
        first = self.post("/api/analytics/import-csv", {"csv": csv_data})
        second = self.post("/api/analytics/import-csv", {"csv": csv_data})
        self.assertEqual(first["imported"], 1)
        self.assertEqual(second["imported"], 0)
        self.assertEqual(second["skipped_duplicates"], 1)
        with app.dbopen() as db:
            row = db.execute("SELECT merchant,orders,commission_inr FROM affiliate_report_rows").fetchone()
        self.assertEqual(row["merchant"], "flipkart")
        self.assertEqual(row["orders"], 2)
        self.assertEqual(row["commission_inr"], 35.5)

    def test_report_rejects_unknown_merchant(self):
        result = self.post("/api/analytics/import-csv", {
            "csv": "merchant,report_date,clicks,orders,commission_inr\nother,2026-12-01,1,0,0\n"
        })
        self.assertEqual(len(result["errors"]), 1)


if __name__ == "__main__":
    unittest.main()
