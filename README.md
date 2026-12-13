# Pinterest Auto-Poster (Amazon affiliate)

Give it a product photo and an Amazon affiliate link. It asks Claude to
write the title, description, alt text and pick a board, then posts the
pin to Pinterest in one API call.

```
python post_pin.py --image ./photos/mug.jpg \
    --link "https://www.amazon.com/dp/B0EXAMPLE?tag=yourtag-20"
```

That's the whole day-to-day flow — one command per product.

## One-time setup

### 1. Create a Pinterest developer app

1. Go to https://developers.pinterest.com/apps/ and create an app.
2. Note the **App ID (client id)** and **App secret (client secret)**.
3. Under the app's settings, add a redirect URI — anything works as long
   as it matches exactly what you put in `.env`, e.g. `https://localhost/callback`.
4. Your app starts on **Trial access**. Pins you create will only be
   visible to you (sandbox), not the public. Once you've successfully run
   this script and created a sandbox pin, use that as your demo and apply
   for **Standard access** from the app dashboard (Pinterest asks for a
   short screen recording of the OAuth login working — running
   `pinterest_auth.py` once and showing it succeed is enough). Approval is
   reviewed by Pinterest's team and isn't instant, so budget a few days
   before pins can go fully public.

### 2. Get an Anthropic API key

This script calls Claude on its own (outside of any chat), so it needs its
own key: https://console.anthropic.com/settings/keys

### 3. Install & configure

```
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env` with:
- `ANTHROPIC_API_KEY`
- `PINTEREST_CLIENT_ID`, `PINTEREST_CLIENT_SECRET`, `PINTEREST_REDIRECT_URI`
  (must match what you registered in step 1)

### 4. Authorize once

```
python pinterest_auth.py
```

Opens a Pinterest login/approval page, then asks you to paste back the
URL you land on. Saves an access + refresh token into `.env`. Tokens are
refreshed automatically after that — you shouldn't need to run this again
unless you revoke access.

### 5. Find your board id

```
python list_boards.py
```

Copy one board id into `DEFAULT_BOARD_ID` in `.env`. It's used as a
fallback whenever the AI can't confidently match one of your existing
boards — day to day, it still tries to pick the best board on its own.

## Using it

```
python post_pin.py --image ./photos/mug.jpg --link "https://www.amazon.com/dp/B0EXAMPLE?tag=yourtag-20"
```

Add `--dry-run` to see the generated title/description/board without
actually posting, useful for checking the copy before you're comfortable
letting it post automatically.

## Notes

- **Affiliate link:** use the real, full Amazon product URL with your
  `?tag=` on it — not a shortened/cloaked link. Pinterest can flag
  cloaked or heavily-redirected links as spam. If you set
  `AMAZON_ASSOCIATE_TAG` in `.env`, the script will append your tag
  automatically to any link you pass without one.
- **Disclosure:** every pin description automatically gets "As an Amazon
  Associate I earn from qualifying purchases." appended — required for
  affiliate compliance and left in on purpose, don't strip it out.
- **Images:** passed straight from your disk as base64 — no image
  hosting needed.
- **Batching many products:** once this single-pin flow is working
  reliably, it's a small step to loop it over a folder of
  `image.jpg` + `link.txt` pairs, or wire it to a schedule — happy to
  build that next once you've test-run this a few times.
