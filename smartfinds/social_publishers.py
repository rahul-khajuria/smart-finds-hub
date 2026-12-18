"""Fail-closed official social publishing adapters.

No third-party SDKs or paid services. Live publishing is disabled unless the
platform-specific enable flag is explicitly set. Tokens are read from env only.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request


class PublishError(RuntimeError):
    pass


def _enabled(name):
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes"}


def _request(method, url, token, payload=None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1200]
        raise PublishError(f"Social API returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise PublishError(f"Could not reach social API: {exc.reason}") from exc


def publish_facebook_page(*, message, link=None, dry_run=True):
    """Publish a text/link post to a Facebook Page Feed."""
    page_id = os.environ.get("META_PAGE_ID", "").strip()
    token = os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()
    if not page_id or not token:
        raise PublishError("Set META_PAGE_ID and META_PAGE_ACCESS_TOKEN locally.")
    if not message and not link:
        raise PublishError("A Facebook post needs message or link.")
    payload = {"message": message}
    if link:
        payload["link"] = link
    if dry_run:
        return {"status": "dry_run", "platform": "facebook", "endpoint": f"/{page_id}/feed", "payload": payload}
    if not _enabled("SMARTFINDS_FB_PUBLISH_ENABLED"):
        raise PublishError("Facebook live publishing is disabled. Set SMARTFINDS_FB_PUBLISH_ENABLED=true only after approval.")
    version = os.environ.get("META_GRAPH_API_VERSION", "v27.0").strip()
    result = _request("POST", f"https://graph.facebook.com/{version}/{page_id}/feed", token, payload)
    post_id = result.get("id")
    if not post_id:
        raise PublishError("Facebook API did not return a post ID; post is not marked published.")
    return {"status": "published", "platform": "facebook", "post_id": post_id}


def publish_pinterest_pin(*, board_id, title, description, link, image_url, dry_run=True):
    """Create an image Pin on an owned Pinterest board."""
    token = os.environ.get("PINTEREST_ACCESS_TOKEN", "").strip()
    if not token:
        raise PublishError("Set PINTEREST_ACCESS_TOKEN locally after OAuth authorization.")
    if not board_id or not title or not image_url:
        raise PublishError("Pinterest requires board_id, title, and image_url.")
    if not image_url.startswith("https://"):
        raise PublishError("Pinterest image_url must be a publicly accessible HTTPS URL.")
    payload = {
        "board_id": str(board_id),
        "title": title[:100],
        "description": (description or "")[:800],
        "link": link or "",
        "media_source": {"source_type": "image_url", "url": image_url},
    }
    if dry_run:
        return {"status": "dry_run", "platform": "pinterest", "endpoint": "/v5/pins", "payload": payload}
    if not _enabled("SMARTFINDS_PIN_PUBLISH_ENABLED"):
        raise PublishError("Pinterest live publishing is disabled. Set SMARTFINDS_PIN_PUBLISH_ENABLED=true only after approval.")
    result = _request("POST", "https://api.pinterest.com/v5/pins", token, payload)
    pin_id = result.get("id")
    if not pin_id:
        raise PublishError("Pinterest API did not return a Pin ID; post is not marked published.")
    return {"status": "published", "platform": "pinterest", "post_id": pin_id}


def publish_instagram_reel(*, ig_user_id, video_url, caption, dry_run=True):
    """Create, poll, and publish an Instagram Reel using Meta's Graph API."""
    token = os.environ.get("META_IG_ACCESS_TOKEN", "").strip() or os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()
    if not ig_user_id or not token:
        raise PublishError("Set META_IG_USER_ID and META_IG_ACCESS_TOKEN locally.")
    if not video_url.startswith("https://"):
        raise PublishError("Instagram requires a publicly accessible HTTPS video URL.")
    version = os.environ.get("META_GRAPH_API_VERSION", "v27.0").strip()
    base = f"https://graph.facebook.com/{version}/{ig_user_id}"
    params = urllib.parse.urlencode({
        "media_type": "REELS", "video_url": video_url,
        "caption": caption or "", "share_to_feed": "true",
    })
    if dry_run:
        return {"status": "dry_run", "platform": "instagram", "endpoint": f"/{ig_user_id}/media", "video_url": video_url}
    if not _enabled("SMARTFINDS_IG_PUBLISH_ENABLED"):
        raise PublishError("Instagram live publishing is disabled. Set SMARTFINDS_IG_PUBLISH_ENABLED=true only after approval.")
    container = _request("POST", f"{base}/media?{params}", token)
    creation_id = container.get("id")
    if not creation_id:
        raise PublishError("Instagram did not return a media container ID.")
    import time
    for _ in range(20):
        status = _request("GET", f"https://graph.facebook.com/{version}/{creation_id}?fields=status_code", token)
        code = status.get("status_code")
        if code == "FINISHED":
            break
        if code in {"ERROR", "EXPIRED"}:
            raise PublishError(f"Instagram media container failed: {code}")
        time.sleep(3)
    else:
        raise PublishError("Instagram media container did not finish processing in 60 seconds.")
    published = _request("POST", f"{base}/media_publish?{urllib.parse.urlencode({'creation_id': creation_id})}", token)
    media_id = published.get("id")
    if not media_id:
        raise PublishError("Instagram did not return a published media ID.")
    return {"status": "published", "platform": "instagram", "post_id": media_id}
