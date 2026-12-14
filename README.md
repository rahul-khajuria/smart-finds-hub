# Smart Finds Hub

Local-first Amazon affiliate content workspace. Phase 1 provides product intake, CSV candidate import, template-based content drafts, and human approval using only the Python standard library.

## Quick start

Requirements: Python 3.10+; no pip packages required.

```bash
git clone https://github.com/rahul-khajuria/smart-finds-hub.git
cd smart-finds-hub
python app.py
```

Open http://127.0.0.1:8787. The SQLite database is created in data/smart_finds.sqlite3 and is ignored by Git. Optional settings: SMART_FINDS_DB, SMART_FINDS_HOST, SMART_FINDS_PORT. The server binds to localhost by default; do not expose it directly to the public internet.

## Phase 1 features

- Manual product entry: title, Amazon URL, affiliate URL, image URL, category, verified notes.
- CSV import for discovery candidates from sources you are permitted to use. Required columns: title, amazon_url, image_url. Optional: affiliate_url, category, notes.
- CSV candidates start in candidate status; manual entries start in draft status.
- Template-based content generation adds affiliate disclosure and moves the product to review.
- Approve marks a draft approved; it does not publish anything.

## API

- GET /health
- GET /api/products and GET /api/products/{id}
- POST /api/products
- POST /api/import/csv with JSON body containing csv
- POST /api/products/{id}/draft
- PATCH /api/products/{id}/status (draft, candidate, review, approved, archived)

## Cost and compliance

No paid AI API is used in Phase 1. Drafts are deterministic templates, not LLM output. CSV import does not scrape Amazon; only import data from sources whose terms permit it. Use official Associates tools/APIs only when your account is eligible. Keep affiliate URLs intact, verify product facts and image rights, and check required disclosure wording. Never claim Riya personally used a product. This local app is not connected to the deployed Vercel site or social publishing APIs yet.

The original Pinterest scripts remain separate and still require their existing credentials. The Anthropic-based Pinterest script may incur API charges; this workspace does not call it.

See docs/ROADMAP.md for later phases.
