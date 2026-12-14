"""Meesho-focused Instagram comment-to-DM primitives.

This module is deliberately opt-in: it parses Meta comment webhooks, matches a
configured keyword, validates the private-reply window, and can send one private
reply only when explicitly enabled. It never scrapes Instagram or Meesho.
"""
import hashlib
import hmac
import json
import os
import re
import sqlite3
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError


def verify_webhook_signature(raw_body, signature_header, app_secret):
    if not raw_body or not signature_header or not app_secret:
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def parse_comment_events(payload):
    """Return normalized comments from Meta's Instagram comments webhook."""
    events = []
    if not isinstance(payload, dict):
        return events
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "comments":
                continue
            value = change.get("value") or {}
            media = value.get("media") or {}
            comment_id = str(value.get("id") or value.get("comment_id") or "").strip()
            media_id = str(media.get("id") or value.get("media_id") or "").strip()
            text = str(value.get("text") or "").strip()
            user = value.get("from") or {}
            if comment_id and media_id and text:
                events.append({
                    "comment_id": comment_id,
                    "media_id": media_id,
                    "text": text,
                    "user_id": str(user.get("id") or ""),
                    "username": str(user.get("username") or ""),
                    "timestamp": value.get("timestamp"),
                })
    return events


def keyword_matches(comment_text, keywords):
    text = (comment_text or "").casefold()
    for keyword in keywords:
        word = str(keyword).strip().casefold()
        if word and re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text):
            return True
    return False


def within_private_reply_window(comment_timestamp, now=None, days=7):
    """Meta private replies must be sent within seven days of the comment."""
    if not comment_timestamp:
        return False
    try:
        if isinstance(comment_timestamp, (int, float)):
            created = datetime.fromtimestamp(comment_timestamp, timezone.utc)
        else:
            created = datetime.fromisoformat(str(comment_timestamp).replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        age = current - created.astimezone(timezone.utc)
        return timedelta(0) <= age <= timedelta(days=days)
    except (ValueError, TypeError, OverflowError):
        return False


def build_private_reply(product_title, affiliate_url, disclosure):
    """Build a transparent product-link reply; caller must supply a verified link."""
    parsed = urllib.parse.urlparse((affiliate_url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("A valid Meesho affiliate URL is required.")
    title = str(product_title or "the product").strip()[:120]
    note = str(disclosure or "").strip()[:240]
    message = f"Here is the Meesho link for {title}: {affiliate_url.strip()}"
    if note:
        message += f"\\n\\n{note}"
    if len(message) > 1000:
        raise ValueError("Private reply exceeds the 1000-character safety limit.")
    return message


def init_store(db_path):
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS instagram_comment_replies (
          comment_id TEXT PRIMARY KEY, media_id TEXT NOT NULL, product_id TEXT NOT NULL,
          status TEXT NOT NULL, response_id TEXT, error TEXT,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")


def claim_comment(db_path, comment_id, media_id, product_id):
    """Atomically claim a comment so duplicate webhook deliveries do not DM twice."""
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as db:
        cur = db.execute("""INSERT OR IGNORE INTO instagram_comment_replies
          (comment_id,media_id,product_id,status,created_at,updated_at)
          VALUES(?,?,?,'processing',?,?)""",
          (str(comment_id), str(media_id), str(product_id), now, now))
        return cur.rowcount == 1


def finish_comment(db_path, comment_id, response_id=None, error=None):
    status = "sent" if response_id else "failed"
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as db:
        db.execute("""UPDATE instagram_comment_replies
          SET status=?,response_id=?,error=?,updated_at=? WHERE comment_id=?""",
          (status, str(response_id or ""), str(error or "")[:1000], now, str(comment_id)))


def send_private_reply(comment_id, message, access_token=None, graph_version=None):
    """Send one Meta private reply only when the explicit live-send flag is enabled."""
    if os.getenv("SMARTFINDS_IG_SEND_ENABLED", "").lower() != "true":
        raise RuntimeError("Live Instagram replies are disabled. Set SMARTFINDS_IG_SEND_ENABLED=true only after API approval.")
    token = access_token or os.getenv("META_IG_ACCESS_TOKEN", "")
    version = graph_version or os.getenv("META_GRAPH_VERSION", "v27.0")
    if not token:
        raise RuntimeError("META_IG_ACCESS_TOKEN is not configured.")
    if not re.fullmatch(r"v\d+\.\d+", version):
        raise ValueError("Invalid Meta Graph API version.")
    url = f"https://graph.facebook.com/{version}/{urllib.parse.quote(str(comment_id), safe='')}/private_replies"
    body = urllib.parse.urlencode({"message": message, "access_token": token}).encode()
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Meta private reply failed: {exc}") from exc
    if not isinstance(result, dict) or not result.get("id"):
        raise RuntimeError("Meta did not return a private reply ID.")
    return str(result["id"])


def fetch_media_comments(media_id, access_token=None, graph_version=None, max_pages=5):
    """Poll comments on a published media/Reel through the official Graph API."""
    token = access_token or os.getenv("META_IG_ACCESS_TOKEN", "")
    version = graph_version or os.getenv("META_GRAPH_VERSION", "v27.0")
    if not token:
        raise RuntimeError("META_IG_ACCESS_TOKEN is not configured.")
    if not re.fullmatch(r"v\\d+\\.\\d+", version):
        raise ValueError("Invalid Meta Graph API version.")
    base = f"https://graph.facebook.com/{version}/{urllib.parse.quote(str(media_id), safe='')}/comments"
    params = {"fields": "id,text,timestamp,username,from", "limit": "100", "access_token": token}
    next_url = base + "?" + urllib.parse.urlencode(params)
    comments = []
    for _ in range(max(1, min(int(max_pages), 10))):
        request = urllib.request.Request(next_url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(f"Meta comment fetch failed: {exc}") from exc
        if not isinstance(data, dict) or "data" not in data:
            raise RuntimeError("Meta returned an unexpected comments response.")
        for row in data.get("data", []):
            user = row.get("from") or {}
            comments.append({
                "comment_id": str(row.get("id") or ""),
                "media_id": str(media_id),
                "text": str(row.get("text") or ""),
                "user_id": str(user.get("id") or ""),
                "username": str(row.get("username") or user.get("username") or ""),
                "timestamp": row.get("timestamp"),
            })
        next_url = (data.get("paging") or {}).get("next")
        if not next_url:
            break
        # Only follow HTTPS Graph API pagination URLs.
        parsed_next = urllib.parse.urlparse(next_url)
        if parsed_next.scheme != "https" or parsed_next.netloc not in {"graph.facebook.com", "graph.instagram.com"}:
            raise RuntimeError("Meta returned an unsafe pagination URL.")
    return comments


def scan_registered_reel(db_path, media_id, product_id, keywords=None, disclosure=None, dry_run=True):
    """Poll a registered Reel and optionally send matching one-time private replies."""
    keywords = keywords or ["link"]
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        product = db.execute(
            "SELECT id,title,affiliate_url,merchant,affiliate_network FROM products WHERE id=?",
            (str(product_id),),
        ).fetchone()
    if not product:
        raise ValueError("Registered Reel product does not exist.")
    if product["merchant"] != "meesho" or product["affiliate_network"] != "meesho":
        raise ValueError("This automation currently supports Meesho products only.")
    if not product["affiliate_url"]:
        raise ValueError("Meesho affiliate URL is missing.")
    init_store(db_path)
    comments = fetch_media_comments(media_id)
    results = []
    for comment in comments:
        cid = comment["comment_id"]
        if not cid or not keyword_matches(comment["text"], keywords):
            continue
        if not within_private_reply_window(comment["timestamp"]):
            results.append({"comment_id": cid, "status": "outside_reply_window"})
            continue
        if not claim_comment(db_path, cid, media_id, product_id):
            results.append({"comment_id": cid, "status": "already_processed"})
            continue
        if dry_run:
            finish_comment(db_path, cid, error="Dry run: no message sent.")
            results.append({"comment_id": cid, "status": "dry_run_match", "username": comment["username"]})
            continue
        try:
            message = build_private_reply(product["title"], product["affiliate_url"], disclosure or "Affiliate link: I may earn a commission if you purchase.")
            reply_id = send_private_reply(cid, message)
            finish_comment(db_path, cid, response_id=reply_id)
            results.append({"comment_id": cid, "status": "sent", "reply_id": reply_id})
        except Exception as exc:
            finish_comment(db_path, cid, error=str(exc))
            results.append({"comment_id": cid, "status": "failed", "error": str(exc)})
    return {"media_id": str(media_id), "comments_seen": len(comments), "matches": results}
