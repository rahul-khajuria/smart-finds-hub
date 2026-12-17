# Integration readiness

| Integration | Current state | Next gate |
|---|---|---|
| Claude + GitHub | Not connected by user | Authorize repository in Claude UI; no runtime API key needed |
| Meesho affiliate | Creator Club eligibility unknown | Verify Creator Club and generate a product-specific affiliate link |
| Instagram | Account type unknown; Page linked | Confirm Professional account, Meta app, OAuth scopes, and test publish |
| Facebook Page | Linked | Authorize Page publishing separately and test a Page post |
| Pinterest | Business account; API access unknown | Request Trial access, test in sandbox, then request Standard for public Pins |
| Flipkart Affiliate | Not joined | Apply and receive approval; then add dedicated merchant/network support |

## Safe defaults

- Live Instagram publishing: disabled until OAuth and a test publish succeed.
- Instagram private replies/DMs: disabled until comment/message permissions and a user-approved test succeeds.
- Facebook publishing: disabled until Page OAuth and a test post succeed.
- Pinterest publishing: disabled until OAuth, board selection, and a test Pin succeed; Trial Pins are sandbox-only.
- Flipkart ingestion/link generation: not implemented until the affiliate account is approved.
- Paid APIs/services: not allowed without explicit user approval.

See [ACCOUNT-SETUP-ZERO-COST.md](ACCOUNT-SETUP-ZERO-COST.md) for account-owner steps. Never store credentials in the repository.