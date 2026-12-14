import tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from smartfinds.scheduling import claim_due, mark_failed, mark_published, schedule_post

class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=str(Path(self.tmp.name)/"schedule.sqlite3")
        self.due=datetime.now(timezone.utc)+timedelta(minutes=2)
    def tearDown(self): self.tmp.cleanup()
    def test_approval_and_affiliate_required(self):
        with self.assertRaisesRegex(ValueError,"Approve"): schedule_post(self.db,"p","instagram",self.due,{},approved=False,affiliate_url="https://a.test/x")
        with self.assertRaisesRegex(ValueError,"affiliate URL"): schedule_post(self.db,"p","instagram",self.due,{},approved=True,affiliate_url="")
    def test_timezone_and_platform_validation(self):
        with self.assertRaisesRegex(ValueError,"timezone"): schedule_post(self.db,"p","instagram","2026-12-20T10:00:00",{},approved=True,affiliate_url="https://a.test/x")
        with self.assertRaisesRegex(ValueError,"platform"): schedule_post(self.db,"p","tiktok",self.due,{},approved=True,affiliate_url="https://a.test/x")
    def test_claim_once_and_require_confirmed_permalink(self):
        schedule_post(self.db,"p","instagram",self.due,{"caption":"draft"},approved=True,affiliate_url="https://a.test/x")
        self.assertEqual(claim_due(self.db,now=datetime.now(timezone.utc)),[])
        job=claim_due(self.db,now=self.due+timedelta(seconds=1))[0]
        self.assertEqual(job["payload"]["caption"],"draft")
        self.assertEqual(claim_due(self.db,now=self.due+timedelta(seconds=2)),[])
        with self.assertRaisesRegex(ValueError,"HTTPS permalink"): mark_published(self.db,job["id"],"123","http://instagram.test/p/123")
        mark_published(self.db,job["id"],"123","https://instagram.com/reel/123")
        self.assertEqual(claim_due(self.db,now=self.due+timedelta(minutes=1)),[])
    def test_failed_jobs_can_retry(self):
        schedule_post(self.db,"p","pinterest",self.due,{},approved=True,affiliate_url="https://a.test/x")
        job=claim_due(self.db,now=self.due+timedelta(seconds=1))[0]; mark_failed(self.db,job["id"],"temporary")
        again=claim_due(self.db,now=self.due+timedelta(seconds=2))[0]
        self.assertEqual(again["attempts"],2)

if __name__=="__main__": unittest.main()
