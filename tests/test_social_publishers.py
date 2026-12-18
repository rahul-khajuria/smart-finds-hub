import os
import unittest
from unittest.mock import patch

from smartfinds import social_publishers as sp


class SocialPublisherTests(unittest.TestCase):
    @patch.dict(os.environ, {"META_PAGE_ID": "123", "META_PAGE_ACCESS_TOKEN": "fake"}, clear=True)
    def test_facebook_dry_run_never_calls_network(self):
        result = sp.publish_facebook_page(message="Hello", link="https://example.com", dry_run=True)
        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["platform"], "facebook")

    @patch.dict(os.environ, {"PINTEREST_ACCESS_TOKEN": "fake"}, clear=True)
    def test_pinterest_dry_run_builds_image_pin(self):
        result = sp.publish_pinterest_pin(
            board_id="123", title="Useful find", description="Details",
            link="https://example.com/product", image_url="https://cdn.example.com/item.jpg",
            dry_run=True,
        )
        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["payload"]["media_source"]["source_type"], "image_url")

    @patch.dict(os.environ, {"META_IG_ACCESS_TOKEN": "fake"}, clear=True)
    def test_instagram_dry_run_requires_public_video(self):
        result = sp.publish_instagram_reel(
            ig_user_id="123", video_url="https://cdn.example.com/reel.mp4",
            caption="Check this out", dry_run=True,
        )
        self.assertEqual(result["status"], "dry_run")
        with self.assertRaises(sp.PublishError):
            sp.publish_instagram_reel(
                ig_user_id="123", video_url="/tmp/reel.mp4", caption="", dry_run=True
            )

    @patch.dict(os.environ, {"META_PAGE_ID": "123", "META_PAGE_ACCESS_TOKEN": "fake"}, clear=True)
    def test_live_facebook_fails_closed_by_default(self):
        with self.assertRaisesRegex(sp.PublishError, "disabled"):
            sp.publish_facebook_page(message="Hello", dry_run=False)

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_credentials_fail_closed(self):
        with self.assertRaisesRegex(sp.PublishError, "META_PAGE_ID"):
            sp.publish_facebook_page(message="Hello", dry_run=True)
        with self.assertRaisesRegex(sp.PublishError, "PINTEREST_ACCESS_TOKEN"):
            sp.publish_pinterest_pin(
                board_id="123", title="Pin", description="", link="",
                image_url="https://cdn.example.com/x.jpg", dry_run=True
            )


if __name__ == "__main__":
    unittest.main()
