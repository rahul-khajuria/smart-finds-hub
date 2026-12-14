"""Opt-in Instagram Reels publishing through Meta's official Content Publishing API.

Meta fetches the video from a publicly accessible HTTPS URL. This module never
uploads local files to an unapproved third-party host and never publishes unless
SMARTFINDS_IG_PUBLISH_ENABLED=true is explicitly set.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request
from urllib.error import HTTPError, URLError


def _config():
    if os.getenv("SMARTFINDS_IG_PUBLISH_ENABLED", "").lower() != "true":
        raise RuntimeError("Instagram Reel publishing is disabled. Set SMARTFINDS_IG_PUBLISH_ENABLED=true only after Meta app approval.")
    token = os.getenv("META_IG_ACCESS_TOKEN", "")
    ig_user_id = os.getenv("META_IG_USER_ID", "")
    version = os.getenv("META_GRAPH_VERSION", "v27.0")
    if not token or not ig_user_id:
        raise RuntimeError("Set META_IG_ACCESS_TOKEN and META_IG_USER_ID in your local environment.")
    if not re.fullmatch(r"v\d+\.\d+", version):
        raise ValueError("Invalid Meta Graph API version.")
    return token, ig_user_id, version


def _request(method, url, fields=None, timeout=30):
    data = urllib.parse.urlencode(fields or {}).encode() if method == "POST" else None
    request = urllib.request.Request(
        url, data=data, method=method,
        headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError) as exc:
        detail = ""
        if isinstance(exc, HTTPError):
            try:
                detail = exc.read().decode("utf-8")[:1200]
            except Exception:
                pass
        raise RuntimeError(f"Meta API request failed: {exc} {detail}") from exc
    if not isinstance(result, dict):
        raise RuntimeError("Meta returned an unexpected response.")
    if result.get("error"):
        raise RuntimeError("Meta API error: " + str(result["error"]))
    return result


def create_reel_container(video_url, caption, share_to_feed=True):
    token, ig_user_id, version = _config()
    parsed = urllib.parse.urlparse((video_url or "").strip())
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Reel video must have a publicly accessible HTTPS URL.")
    if len(caption or "") > 2200:
        raise ValueError("Instagram caption exceeds 2,200 characters.")
    url = f"https://graph.facebook.com/{version}/{urllib.parse.quote(ig_user_id, safe='')}/media"
    result = _request("POST", url, {
        "media_type": "REELS",
        "video_url": video_url.strip(),
        "caption": caption or "",
        "share_to_feed": "true" if share_to_feed else "false",
        "access_token": token,
    }, timeout=45)
    if not result.get("id"):
        raise RuntimeError("Meta did not return a Reel container ID.")
    return str(result["id"])


def wait_for_container(container_id, max_wait_seconds=600, poll_seconds=10):
    token, _, version = _config()
    url = f"https://graph.facebook.com/{version}/{urllib.parse.quote(str(container_id), safe='')}"
    deadline = time.monotonic() + max(30, min(int(max_wait_seconds), 900))
    while time.monotonic() < deadline:
        result = _request("GET", url + "?" + urllib.parse.urlencode({
            "fields": "status_code,status",
            "access_token": token,
        }))
        status = str(result.get("status_code", "")).upper()
        if status == "FINISHED":
            return result
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError("Reel container is " + status + ": " + str(result.get("status", "")))
        time.sleep(max(5, min(int(poll_seconds), 30)))
    raise TimeoutError("Meta Reel container did not finish processing before timeout.")


def publish_reel(container_id):
    token, ig_user_id, version = _config()
    url = f"https://graph.facebook.com/{version}/{urllib.parse.quote(ig_user_id, safe='')}/media_publish"
    result = _request("POST", url, {
        "creation_id": str(container_id),
        "access_token": token,
    }, timeout=45)
    if not result.get("id"):
        raise RuntimeError("Meta did not return a published media ID.")
    return str(result["id"])


def get_published_media(media_id):
    token, _, version = _config()
    url = f"https://graph.facebook.com/{version}/{urllib.parse.quote(str(media_id), safe='')}"
    result = _request("GET", url + "?" + urllib.parse.urlencode({
        "fields": "id,permalink,media_type,timestamp",
        "access_token": token,
    }))
    if not result.get("id") or not result.get("permalink"):
        raise RuntimeError("Meta did not confirm a published permalink.")
    return result


def publish_reel_from_url(video_url, caption, share_to_feed=True):
    container_id = create_reel_container(video_url, caption, share_to_feed)
    status = wait_for_container(container_id)
    media_id = publish_reel(container_id)
    media = get_published_media(media_id)
    return {
        "container_id": container_id,
        "container_status": status.get("status_code"),
        "media_id": media_id,
        "permalink": media["permalink"],
        "media_type": media.get("media_type", "REELS"),
        "timestamp": media.get("timestamp"),
    }
