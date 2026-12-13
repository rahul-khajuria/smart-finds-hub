"""
One-time setup: authorize this app against your Pinterest account and save
an access token + refresh token into .env.

Run this once (and again only if you ever need to re-authorize):

    python pinterest_auth.py

Requires PINTEREST_CLIENT_ID, PINTEREST_CLIENT_SECRET and
PINTEREST_REDIRECT_URI to already be set in .env (see .env.example and the
README for how to create the Pinterest app and get these).
"""

import base64
import os
import urllib.parse
import webbrowser

import requests
from dotenv import load_dotenv, set_key

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(ENV_PATH)

CLIENT_ID = os.environ.get("PINTEREST_CLIENT_ID")
CLIENT_SECRET = os.environ.get("PINTEREST_CLIENT_SECRET")
REDIRECT_URI = os.environ.get("PINTEREST_REDIRECT_URI")

SCOPES = "boards:read,boards:write,pins:read,pins:write"

AUTHORIZE_URL = "https://www.pinterest.com/oauth/"
TOKEN_URL = "https://api.pinterest.com/v5/oauth/token"


def main():
    if not (CLIENT_ID and CLIENT_SECRET and REDIRECT_URI):
        raise SystemExit(
            "Set PINTEREST_CLIENT_ID, PINTEREST_CLIENT_SECRET and "
            "PINTEREST_REDIRECT_URI in .env first (copy .env.example to .env)."
        )

    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPES,
    }
    auth_url = f"{AUTHORIZE_URL}?{urllib.parse.urlencode(params)}"

    print("\n1. Open this URL, log into Pinterest, and click Allow:\n")
    print(f"   {auth_url}\n")
    try:
        webbrowser.open(auth_url)
    except Exception:
        pass

    print(
        "2. Pinterest will redirect you to your redirect URI with the page "
        "showing an error/blank page — that's expected. Copy the FULL URL "
        "from your browser's address bar and paste it below.\n"
    )
    redirected_url = input("Paste the full redirected URL here: ").strip()

    parsed = urllib.parse.urlparse(redirected_url)
    code = urllib.parse.parse_qs(parsed.query).get("code", [None])[0]
    if not code:
        raise SystemExit(
            "Couldn't find a 'code' parameter in that URL. Make sure you "
            "pasted the full URL after approving access."
        )

    basic = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    resp = requests.post(
        TOKEN_URL,
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
        },
        timeout=30,
    )
    resp.raise_for_status()
    tokens = resp.json()

    set_key(ENV_PATH, "PINTEREST_ACCESS_TOKEN", tokens["access_token"])
    if tokens.get("refresh_token"):
        set_key(ENV_PATH, "PINTEREST_REFRESH_TOKEN", tokens["refresh_token"])

    print("\nSaved PINTEREST_ACCESS_TOKEN (and refresh token) to .env.")
    print("Next: run `python list_boards.py` to see your board IDs.")


if __name__ == "__main__":
    main()
