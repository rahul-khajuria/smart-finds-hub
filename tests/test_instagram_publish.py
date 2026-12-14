import os
import unittest
from unittest.mock import patch

from smartfinds import instagram_publish as ig


class InstagramReelPublishingTests(unittest.TestCase):
    @patch.dict(os.environ, {"SMARTFINDS_IG_PUBLISH_ENABLED":"true","META_IG_ACCESS_TOKEN":"test-token","META_IG_USER_ID":"123456","META_GRAPH_VERSION":"v27.0"})
    @patch("smartfinds.instagram_publish._request")
    def test_create_reel_container_uses_reels_media_type(self, request):
        request.return_value={"id":"container-1"}
        result=ig.create_reel_container("https://cdn.example.test/video.mp4","Hello #ad")
        self.assertEqual(result,"container-1")
        args=request.call_args
        self.assertEqual(args.args[0],"POST")
        self.assertEqual(args.args[1],"https://graph.facebook.com/v27.0/123456/media")
        self.assertEqual(args.args[2]["media_type"],"REELS")
        self.assertEqual(args.args[2]["video_url"],"https://cdn.example.test/video.mp4")

    @patch.dict(os.environ, {"SMARTFINDS_IG_PUBLISH_ENABLED":"true","META_IG_ACCESS_TOKEN":"test-token","META_IG_USER_ID":"123456"})
    def test_rejects_non_https_video(self):
        with self.assertRaisesRegex(ValueError,"HTTPS"):
            ig.create_reel_container("http://cdn.example.test/video.mp4","caption")

    @patch.dict(os.environ, {"SMARTFINDS_IG_PUBLISH_ENABLED":"false"}, clear=True)
    def test_live_publish_disabled_by_default(self):
        with self.assertRaisesRegex(RuntimeError,"disabled"):
            ig.create_reel_container("https://cdn.example.test/video.mp4","caption")

    @patch("smartfinds.instagram_publish.get_published_media")
    @patch("smartfinds.instagram_publish.publish_reel")
    @patch("smartfinds.instagram_publish.wait_for_container")
    @patch("smartfinds.instagram_publish.create_reel_container")
    def test_publish_pipeline_returns_confirmed_permalink(self, create, wait, publish, media):
        create.return_value="container-1"
        wait.return_value={"status_code":"FINISHED"}
        publish.return_value="media-1"
        media.return_value={"id":"media-1","permalink":"https://www.instagram.com/reel/abc/","media_type":"REELS"}
        result=ig.publish_reel_from_url("https://cdn.example.test/v.mp4","caption")
        self.assertEqual(result["media_id"],"media-1")
        self.assertEqual(result["permalink"],"https://www.instagram.com/reel/abc/")


if __name__=="__main__":
    unittest.main()
