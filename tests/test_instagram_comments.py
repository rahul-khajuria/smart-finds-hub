import hashlib
import hmac
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smartfinds.instagram_comments import (
    build_private_reply,
    claim_comment,
    finish_comment,
    init_store,
    keyword_matches,
    parse_comment_events,
    verify_webhook_signature,
    within_private_reply_window,
)


class InstagramCommentAutomationTests(unittest.TestCase):
    def test_keyword_matching_is_case_insensitive_and_word_bounded(self):
        self.assertTrue(keyword_matches("Please send LINK", ["link"]))
        self.assertTrue(keyword_matches("link please", ["link"]))
        self.assertFalse(keyword_matches("blink please", ["link"]))
        self.assertFalse(keyword_matches("No thanks", ["link", "price"]))

    def test_parse_comment_webhook(self):
        payload = {
            "entry": [{
                "changes": [{
                    "field": "comments",
                    "value": {
                        "id": "comment-1",
                        "text": "LINK",
                        "media": {"id": "reel-1"},
                        "from": {"id": "user-1", "username": "buyer"},
                    },
                }]
            }]
        }
        events = parse_comment_events(payload)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["comment_id"], "comment-1")
        self.assertEqual(events[0]["media_id"], "reel-1")
        self.assertEqual(events[0]["username"], "buyer")

    def test_private_reply_window_is_seven_days(self):
        now = datetime(2026, 12, 14, tzinfo=timezone.utc)
        self.assertTrue(within_private_reply_window(now - timedelta(days=6), now))
        self.assertTrue(within_private_reply_window(now - timedelta(days=7), now))
        self.assertFalse(within_private_reply_window(now - timedelta(days=8), now))
        self.assertFalse(within_private_reply_window(now + timedelta(minutes=1), now))
        self.assertFalse(within_private_reply_window("not-a-date", now))

    def test_private_reply_contains_verified_meesho_link_and_disclosure(self):
        msg = build_private_reply(
            "Storage organizer",
            "https://www.meesho.com/example?affiliate=abc",
            "Affiliate link: I may earn a commission.",
        )
        self.assertIn("https://www.meesho.com/example?affiliate=abc", msg)
        self.assertIn("Affiliate link", msg)
        with self.assertRaises(ValueError):
            build_private_reply("Bad", "javascript:alert(1)", "Disclosure")

    def test_webhook_signature(self):
        body = b'{"object":"instagram"}'
        secret = "test-secret"
        signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertTrue(verify_webhook_signature(body, signature, secret))
        self.assertFalse(verify_webhook_signature(body, "sha256=bad", secret))

    def test_comment_claim_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "comments.sqlite3"
            init_store(db)
            self.assertTrue(claim_comment(db, "c-1", "m-1", "p-1"))
            self.assertFalse(claim_comment(db, "c-1", "m-1", "p-1"))
            finish_comment(db, "c-1", response_id="meta-reply-1")
            import sqlite3
            with sqlite3.connect(db) as conn:
                row = conn.execute(
                    "SELECT status,response_id FROM instagram_comment_replies WHERE comment_id='c-1'"
                ).fetchone()
            self.assertEqual(row, ("sent", "meta-reply-1"))


if __name__ == "__main__":
    unittest.main()
