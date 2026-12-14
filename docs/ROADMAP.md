# Smart Finds Hub Automation — Development Roadmap

## Product goal
Build a low-cost affiliate content workflow: discover candidate products, import one product, generate compliant content and a Riya virtual-influencer video, review it, publish through supported platform APIs, and measure available performance data.

## Constraints and principles
- Target zero recurring infrastructure cost; disclose any unavoidable paid usage or platform eligibility requirement before adopting it.
- Do not scrape Amazon pages or invent sales/ranking data. Use official Associates tools/APIs where the account is eligible, and clearly label manual research/import otherwise.
- Keep affiliate links intact and include clear affiliate disclosures.
- Riya is an original fictional AI character. Disclose AI-generated/virtual identity where required; never imply she personally used a product or make unsupported product claims.
- Treat social publishing as platform-specific adapters. A successful API response is not proof of public distribution; verify visibility/status where the API supports it.
- Never commit credentials, tokens, cookies, or .env files.

## Phases

### Phase 0 — Repository and access audit
- Review current Pinterest OAuth, token refresh, pin creation, dependencies, and error handling.
- Verify repository history for accidentally committed secrets; rotate any exposed credentials.
- Add/verify .gitignore and safe environment configuration.
- Document Pinterest Trial vs Standard access and public-visibility checks.
**Exit criteria:** security checklist complete; current script behavior and limitations documented.

### Phase 1 — Product intake and content workspace (MVP)
- Add a lightweight product record: product name, Amazon URL, affiliate URL, image URL, category, source, notes, status.
- Validate URLs and preserve the exact affiliate destination.
- Provide manual product entry first; do not depend on unapproved Amazon APIs.
- Generate editable title, caption, description, hashtags, disclosure, and platform variants using templates first.
- Add preview, approval, and export.
**Exit criteria:** one product can be entered once and produce reusable approved content assets.

### Phase 2 — Product research and discovery
- Add curated discovery workflow using Amazon Best Sellers / Movers & Shakers pages or official Associates data where permitted.
- Store source and checked-at timestamp; distinguish observed rank from actual sales.
- Score candidates using available price, category commission rate, relevance, and competition proxies.
**Exit criteria:** candidate list with transparent evidence; no fabricated sales estimates.

### Phase 3 — Riya creative pipeline
- Define character bible: original face reference, age presentation (adult), wardrobe, tone, voice, and disclosure.
- Generate script from verified product facts only.
- Build free/local video assembly: product images, captions, voiceover, logo, CTA, and affiliate disclosure using FFmpeg.
- Keep realistic talking-avatar generation optional because quality/free quotas may require external paid services.
**Exit criteria:** repeatable vertical video generated from one approved product without paid API dependency.

### Phase 4 — Publishing adapters
- Website: publish product to the existing Vercel site through its actual data/content mechanism.
- Facebook and Instagram: use official Meta APIs and verify Page/professional-account permissions, publishing eligibility, and media requirements.
- Pinterest: retain current API client; public publishing requires the appropriate app access level.
- Add per-platform status, permalink, error, and retry-safe idempotency.
**Exit criteria:** one approved content item can be published to each platform for which access is approved; unsupported platforms export a ready-to-post package.

### Phase 5 — Scheduling and operations
- Add queue, scheduled_at, attempts, retry/backoff, duplicate prevention, and audit log.
- Use GitHub Actions only for lightweight scheduled jobs; run video rendering locally or on a user-controlled machine.
**Exit criteria:** scheduled jobs do not duplicate posts and failures are visible/actionable.

### Phase 6 — Analytics
- Track website outbound clicks with privacy-conscious first-party events.
- Import Amazon Associates reports where available; do not infer purchases from clicks.
- Track post URLs, reach/engagement where APIs expose them, and product-level performance.
**Exit criteria:** dashboard separates clicks, reported orders, shipped items, and commission.

## Proposed initial stack
- Keep the current Python Pinterest integration as an adapter.
- Python FastAPI for the first backend; SQLite for local MVP.
- Next.js dashboard only if/when a UI is needed; reuse the existing Vercel site's current architecture after inspecting it.
- FFmpeg + Pillow for local creative assembly.
- GitHub Actions for lightweight scheduled tasks, not long-running video generation.

## Required account access before platform integrations
- Amazon Associates India account and approved Product Advertising API / reporting eligibility (if available).
- Meta Page access plus Instagram Professional account linked to the Page and required app permissions.
- Pinterest app Standard access for public pin publishing.
- Vercel project/repository access for website publishing.
No passwords or raw access tokens should be shared in chat. Use environment variables or OAuth flows.
