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
        if word and re.search(r"(?<!\\w)" + re.escape(word) + r"(?!\\w)", text):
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
    if not re.fullmatch(r"v\\d+\\.\\d+", version):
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
