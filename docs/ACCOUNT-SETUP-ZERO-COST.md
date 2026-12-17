# Zero-cost account setup and integration runbook

This repository is designed to start at **₹0 recurring spend**. This document separates what can be configured now from what requires account-owner approval. No passwords, OAuth tokens, client secrets, or recovery codes belong in Git, issues, screenshots, or chat.

## 1. Claude + GitHub (developer workflow only)

Claude Pro and the GitHub connection are separate from the Smart Finds Hub runtime. Connecting a repository to Claude lets Claude inspect/edit repository context where supported; it does **not** authorize Smart Finds Hub to publish social posts, generate affiliate links, or call the Claude API.

1. Open Claude Settings / Integrations (or the GitHub connector entry point available in your Claude account).
2. Choose GitHub and authorize the GitHub account that owns rahul-khajuria/smart-finds-hub.
3. Select only this repository.
4. In Claude, open the repository/project and verify README.md and docs/AUTOMATION.md are visible.
5. Keep any Claude API key out of this project. The local product-copy workflow must continue to work without a paid Anthropic API call.

If repository access is not offered by the current Claude plan/account UI, do not upgrade just for this project; continue using the existing GitHub connection in ChatGPT or local Git.

## 2. Meesho: first verify Creator Club eligibility

A normal Meesho shopping account is not proof of affiliate/creator access.

1. Sign in to the Meesho app using the account you intend to use.
2. Look for Creator Club / creator monetization / affiliate or share-and-earn tools in the account/profile area.
3. Open the feature and check whether it explicitly lets you create a product-specific affiliate/referral link and shows tracking or earnings.
4. If the feature is absent, unavailable, or waitlisted, treat Meesho affiliate access as **not enabled**. Do not paste ordinary product URLs into the affiliate URL field.
5. Once eligible, generate one test product link in Meesho itself. Add that exact product to Smart Finds Hub with Merchant=Meesho, Affiliate network=Meesho, and the generated link. Verify the destination opens the correct product and that the platform labels it as your referral link.

No scraping, reverse-engineering, or guessed link parameters. The app stores the exact link you provide; it does not manufacture Meesho links.

## 3. Instagram + Facebook Page

The Facebook Page being linked is useful, but the Instagram account type and API authorization still need checking.

1. In Instagram, open Settings and privacy → Account type and tools. Confirm whether the account is Personal, Creator, or Business.
2. If Personal, decide whether to switch to Creator or Business. Official publishing APIs are for professional accounts; personal accounts are not eligible.
3. In Meta Business Suite, confirm the Instagram profile is linked to the Smart Finds Hub Facebook Page and that you have full control / content permissions for the Page.
4. Visit Meta for Developers and create a free developer app for your own Page/account. Choose the Instagram content-management use case/login flow currently offered in the app dashboard.
5. Request only the permissions required for the actions you intend to test: account basic access and content publishing first; comments and messaging only later if you explicitly want the LINK comment reply feature.
6. Add your own account as an app role/tester if the dashboard requires it. Complete any required test-user or app-review steps shown by Meta.
7. Authorize the app through its official OAuth screen. Keep tokens in a local .env file or a deployment secret store—not in chat, source code, browser JavaScript, or screenshots.

Important: A professional account and successful OAuth are separate prerequisites. We will keep publishing and DMs disabled until a real test confirms the account ID, granted scopes, and a successful post. Facebook Page publishing is a separate destination and will be tested separately from Instagram.

## 4. Pinterest Business

Your Business account is the correct account type to administer an app, but it does not automatically grant API access.

1. Open Pinterest Developers → My apps / Connect app while signed into the Business account.
2. Verify the email, accept Developer Terms, and submit the free Trial access request.
3. After approval, create/configure the app and register an exact HTTPS redirect URI for the eventual OAuth callback. Do not use a made-up callback URL.
4. Request only the scopes needed for organic content: board read access and Pin creation/write access. Avoid ads scopes.
5. Use the official OAuth flow and store client secret/access/refresh tokens only in local environment variables or a secure secret store.
6. Trial access is suitable for API testing, but Pins/boards created under Trial are sandbox entities visible only to the creator. Request Standard access before expecting public production Pins.

The dashboard can continue generating Pinterest-specific copy and images locally while API access is pending.

## 5. Flipkart Affiliate

Flipkart is optional; Amazon and any eligible Meesho products can be used first.

1. Apply through the official Flipkart Affiliate portal.
2. Complete the application with the Smart Finds Hub website/social properties you actually control.
3. Wait for approval and sign in to the affiliate dashboard.
4. Generate a product-specific special/affiliate link using the portal's supported tools.
5. Add it to the catalog as Merchant=Other (until the Flipkart merchant enum is implemented) and Affiliate network=none only if you are not yet using it. **Do not mark a Flipkart product affiliate-ready until its link can be stored as a dedicated Flipkart network.**

Current app schema does not yet have a Flipkart merchant/network enum or API/report importer. This is a follow-on code change after approval, not something to work around by mislabelling it Amazon or Meesho.

## 6. Zero-cost operating rules

- Keep product discovery manual/CSV until an approved free data source is confirmed. Do not scrape marketplace pages.
- Use local FFmpeg + eSpeak NG for draft video generation. It is offline and does not require hosted video credits; it is not realistic lip-sync.
- Do not add paid LLM calls, hosted video, paid scheduler, paid link shortener, or new storage. Claude Pro does not mean the Claude API is included.
- Local SQLite and local drafts remain the source of truth. Vercel static hosting is not a persistent SQLite database or an always-on worker.
- Publishing video/Reels requires media reachable by the platform over public HTTPS. Before using a public media host, check whether an existing server/storage account can serve only approved media securely. Do not expose the app/database.
- All posts remain human-approved. Live publishing, comment replies, and DMs stay off until individually tested and explicitly enabled.
- Every merchant gets its own product record, affiliate link, disclosure, campaign and performance attribution. Never cross-wire Amazon, Meesho, and Flipkart URLs.
- Never claim Riya personally used a product. Do not invent ratings, discounts, sales, reviews, stock, or product specifications.

## 7. What to report back (no secrets)

Reply with only these non-sensitive outcomes:
- Meesho: Creator Club visible / not visible / waitlisted; product affiliate-link button visible / not visible.
- Instagram: Personal / Creator / Business; linked to Smart Finds Hub Page: yes/no.
- Meta app: created / not created; Instagram publishing permission approved / pending / not requested.
- Pinterest: Trial app approved / pending / not applied; Standard access approved / pending / not applied.
- Flipkart: application submitted / approved / rejected / not started.
- Claude GitHub: repository visible in Claude / not visible.

Do not send tokens, client secrets, app secrets, full account IDs, or private account screenshots.