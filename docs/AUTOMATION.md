# Smart Finds Hub automation architecture

## Current implementation

- One SQLite catalog supports Amazon, Meesho, and other merchant product records.
- Manual entry and CSV import are available in the local dashboard.
- Merchant product URL and affiliate URL are separate fields. The app does not fabricate affiliate URLs.
- Existing Amazon-only databases are migrated by adding merchant/product URL fields and retaining the old Amazon URL column.
- Local content generation creates separate Instagram, Facebook, and Pinterest copy drafts.
- Drafts enter review; approval is a separate action and is not a publish operation.
- Python standard library only for the product workspace. No paid AI API is called.

## Local start

```bash
python app.py
```

Open http://127.0.0.1:8787. The app binds to localhost by default. Do not expose the development server directly to the internet.

## Video pipeline

`scripts/render_video.py` uses FFmpeg and eSpeak NG to create a vertical MP4 with a static approved Riya portrait, product visuals, and offline narration. It is not photorealistic lip-sync. Keep image assets local and confirm usage rights.

## Social publishing

Instagram, Facebook, and Pinterest content is generated, but actual publishing adapters are not yet connected. Publishing requires official API access, OAuth, the right account type/scopes, and any required app review. Use platform APIs only. Do not use browser automation or scrape pages to publish.

Before a job can be marked published, the platform must return a real post ID and public permalink. A review approval is not a publication confirmation. Keep tokens outside Git and add a global pause switch before enabling any live publisher.

## Affiliate programs

Amazon and Meesho product links can be stored. The user must create/paste the affiliate URL from their own eligible account. This repository does not currently generate Meesho tracking links, fetch marketplace product catalogs, or import commission reports. Flipkart is not required for the current catalog and can be added as another merchant/network when the user joins its affiliate program.

Use only permitted product data sources and official program resources. Do not scrape Amazon or Meesho pages. Follow each program's current disclosure, image, link, and content rules. The generated generic affiliate disclosure is a draft and must be checked against each program's current terms.

## Analytics

The earlier analytics module records first-party outbound clicks. Clicks must never be presented as orders or commission. Conversion/earnings data should be imported from official affiliate reports and attributed only where the report supports it.

## Next integration steps

1. Wire the review queue into the dashboard and API with idempotent jobs.
2. Add official Meta publishing for Facebook Pages and eligible Instagram professional accounts.
3. Add official Pinterest Pin publishing after app access is confirmed.
4. Connect the separate Vercel website repository to the same canonical catalog.
5. Add scheduler, retries, rate limits, and global pause.
6. Add official Amazon/Meesho report import for orders and commissions.
7. Add privacy-conscious click analytics and link redirect validation.

## Test

```bash
python -m compileall -q app.py smartfinds scripts
python -m unittest discover -s tests -v
```

GitHub Actions is configured to run compile and unit checks.

## Account onboarding and implementation boundary

See [ACCOUNT-SETUP-ZERO-COST.md](ACCOUNT-SETUP-ZERO-COST.md) for the exact account-owner steps. The codebase currently has a Meesho-specific Instagram Reel publisher/comment-reply foundation, but it is not authorized against the user's live account. Facebook Page publishing and Pinterest publishing are not connected. Pinterest Business status alone is not API authorization; Trial access creates sandbox-only Pins, and Standard access is needed for public production Pins. Flipkart is not enabled in the product schema yet. Do not enable any live channel until its own OAuth authorization and test publish have succeeded.
