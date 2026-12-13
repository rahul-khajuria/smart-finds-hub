"""
Small shared helper for talking to the Pinterest v5 API, including
transparently refreshing the access token when it's expired.
"""

import base64
import os

import requests
from dotenv import load_dotenv, set_key

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(ENV_PATH)

API_BASE = "https://api.pinterest.com/v5"
TOKEN_URL = f"{API_BASE}/oauth/token"


def _refresh_access_token():
    client_id = os.environ["PINTEREST_CLIENT_ID"]
    client_secret = os.environ["PINTEREST_CLIENT_SECRET"]
    refresh_token = os.environ["PINTEREST_REFRESH_TOKEN"]

    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    resp = requests.post(
        TOKEN_URL,
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={"grant_type": "refresh_token", "refresh_token": refresh_token},
        timeout=30,
    )
    resp.raise_for_status()
    tokens = resp.json()
    set_key(ENV_PATH, "PINTEREST_ACCESS_TOKEN", tokens["access_token"])
    os.environ["PINTEREST_ACCESS_TOKEN"] = tokens["access_token"]
    return tokens["access_token"]


def pinterest_request(method, path, **kwargs):
    """requests.request against the Pinterest API, auto-refreshing the
    access token once on a 401 before giving up."""
    token = os.environ.get("PINTEREST_ACCESS_TOKEN")
    if not token:
        raise SystemExit(
            "No PINTEREST_ACCESS_TOKEN in .env — run `python pinterest_auth.py` first."
        )

    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token}"

    resp = requests.request(method, f"{API_BASE}{path}", headers=headers, **kwargs)
    if resp.status_code == 401:
        token = _refresh_access_token()
        headers["Authorization"] = f"Bearer {token}"
        resp = requests.request(method, f"{API_BASE}{path}", headers=headers, **kwargs)
    return resp


def list_boards():
    boards = []
    bookmark = None
    while True:
        params = {"page_size": 100}
        if bookmark:
            params["bookmark"] = bookmark
        resp = pinterest_request("GET", "/boards", params=params)
        resp.raise_for_status()
        data = resp.json()
        boards.extend(data.get("items", []))
        bookmark = data.get("bookmark")
        if not bookmark:
            break
    return boards
