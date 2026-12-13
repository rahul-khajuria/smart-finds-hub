"""
The whole flow: give it a local image + an Amazon affiliate link, it asks
Claude to write the pin copy, then posts the pin to Pinterest in one call.

Usage:

    python post_pin.py --image ./photos/mug.jpg \\
        --link "https://www.amazon.com/dp/B0EXAMPLE?tag=yourtag-20"

Run pinterest_auth.py once before using this for the first time.
"""

import argparse
import base64
import json
import mimetypes
import os
import re
import sys

from anthropic import Anthropic
from dotenv import load_dotenv

from pinterest_client import list_boards, pinterest_request

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")
AMAZON_TAG = os.environ.get("AMAZON_ASSOCIATE_TAG", "").strip()

TITLE_LIMIT = 100
DESCRIPTION_LIMIT = 500
DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."


def ensure_affiliate_tag(link: str) -> str:
    """If the link has no ?tag= and we have a default tag configured, add it."""
    if "tag=" in link or not AMAZON_TAG:
        return link
    sep = "&" if "?" in link else "?"
    return f"{link}{sep}tag={AMAZON_TAG}"


def encode_image(path: str):
    media_type = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return media_type, data


def generate_pin_content(client: Anthropic, media_type: str, image_b64: str,
                          link: str, boards: list):
    board_list_text = "\n".join(f"- id: {b['id']}, name: {b['name']!r}" for b in boards) or "(no boards found)"

    prompt = f"""You are writing a Pinterest pin for an Amazon affiliate product,
based on the product photo attached and this destination link: {link}

Available Pinterest boards to choose from:
{board_list_text}

Return ONLY a JSON object (no markdown fences, no commentary) with exactly
these keys:
  "title": catchy Pinterest pin title, <= {TITLE_LIMIT} characters
  "description": engaging, keyword-rich Pinterest description written to make
     people want to click through and buy, <= {DESCRIPTION_LIMIT - len(DISCLOSURE) - 2} characters.
     Do NOT include any affiliate disclosure text yourself — that is added
     automatically afterward.
  "alt_text": short accessibility description of the image, <= 500 characters
  "board_id": the id of the single best-matching board from the list above.
     If none of them are a good fit, use the string "DEFAULT".
  "keywords": array of 5-8 relevant search keywords/hashtags (no # symbol)

Base the title/description on what you can see in the photo (product type,
style, use case) plus the fact that it links to an Amazon product page.
Write like a person who'd actually pin this to save/share it, not like an ad.
"""

    resp = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_b64,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }
        ],
    )

    raw = resp.content[0].text.strip()
    # Strip accidental markdown fences just in case.
    raw = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    return json.loads(raw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True, help="Path to a local image file")
    ap.add_argument("--link", required=True, help="Amazon affiliate product URL")
    ap.add_argument("--dry-run", action="store_true",
                     help="Generate the pin content and print it, but don't post to Pinterest")
    args = ap.parse_args()

    if not os.path.isfile(args.image):
        sys.exit(f"Image not found: {args.image}")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        sys.exit("Set ANTHROPIC_API_KEY in .env first.")

    link = ensure_affiliate_tag(args.link)
    media_type, image_b64 = encode_image(args.image)

    boards = [] if args.dry_run else list_boards()
    default_board_id = os.environ.get("DEFAULT_BOARD_ID", "")

    client = Anthropic(api_key=api_key)
    print("Asking Claude to write the pin...")
    content = generate_pin_content(client, media_type, image_b64, link, boards)

    board_id = content.get("board_id")
    if board_id in (None, "DEFAULT") or not any(b["id"] == board_id for b in boards):
        board_id = default_board_id

    description = content["description"].strip()
    max_desc = DESCRIPTION_LIMIT - len(DISCLOSURE) - 2
    if len(description) > max_desc:
        description = description[: max_desc - 1].rstrip() + "…"
    full_description = f"{description}\n\n{DISCLOSURE}"

    title = content["title"].strip()[:TITLE_LIMIT]
    alt_text = content.get("alt_text", "").strip()[:500]

    print("\n--- Generated pin content ---")
    print(f"Title:       {title}")
    print(f"Description: {full_description}")
    print(f"Board:       {board_id or '(none set — configure DEFAULT_BOARD_ID in .env)'}")
    print(f"Keywords:    {', '.join(content.get('keywords', []))}")
    print(f"Link:        {link}")
    print("------------------------------\n")

    if args.dry_run:
        print("Dry run — not posting to Pinterest.")
        return

    if not board_id:
        sys.exit(
            "No board_id resolved and DEFAULT_BOARD_ID is not set in .env. "
            "Run list_boards.py, pick a board id, and set DEFAULT_BOARD_ID."
        )

    payload = {
        "board_id": board_id,
        "title": title,
        "description": full_description,
        "alt_text": alt_text,
        "link": link,
        "media_source": {
            "source_type": "image_base64",
            "content_type": media_type,
            "data": image_b64,
        },
    }

    print("Posting to Pinterest...")
    resp = pinterest_request("POST", "/pins", json=payload)
    if not resp.ok:
        sys.exit(f"Pinterest API error {resp.status_code}: {resp.text}")

    pin = resp.json()
    pin_id = pin.get("id")
    print(f"\nPosted! Pin id: {pin_id}")
    if pin_id:
        print(f"https://www.pinterest.com/pin/{pin_id}/")
    print(
        "\n(If your Pinterest app only has Trial access, this pin is only "
        "visible to you in sandbox mode — see the README for how to apply "
        "for Standard access to go fully public.)"
    )


if __name__ == "__main__":
    main()
