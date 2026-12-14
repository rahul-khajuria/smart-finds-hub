# Local automation architecture

## Implemented building blocks

- Product intake: manual form and CSV candidate import in the local dashboard.
- Content: deterministic copy templates; no paid LLM/API calls.
- Review: generated copy enters review; approval never auto-publishes.
- Video: `scripts/render_video.py` creates a vertical MP4 locally with FFmpeg and eSpeak NG. It uses an approved Riya portrait as a static visual. This is motion-graphics + narration, not photorealistic lip-sync.
- Queue: `smartfinds/queue.py` stores review/publishing jobs in SQLite.
- Adapter contracts: `smartfinds/publish.py` fails closed until an official platform integration is configured.
- Worker: `scripts/worker.py` inspects approved jobs and reports dry-run status; it cannot publish.
- Analytics: `smartfinds/analytics.py` stores first-party outbound clicks. Amazon purchases/commissions must come from official Associates reports, not inferred from clicks.

## Local video prerequisites

Install FFmpeg and eSpeak NG on the rendering machine. Keep the approved Riya portrait and product images locally and confirm image-use rights.

```bash
python scripts/render_video.py --title "A useful kitchen find" --script "Here is a product worth checking..." --product-image assets/product.jpg --avatar assets/riya.png --output output/product.mp4
```

This offline pipeline has no API fee, but uses local CPU time and creates no mouth movement. Realistic local lip-sync generally requires substantial GPU compute and a compatible model; third-party hosted generation is not enabled.

## Publishing and compliance

Publishing adapters are deliberately disabled until platform-specific OAuth, app review, scopes, and account eligibility are verified. Trial/sandbox access can mean a post is not public. Never mark a job published until the platform returns a real post ID and permalink. Keep tokens outside Git. Each post requires human approval.

Do not scrape Amazon pages. Use Associates resources/APIs only where your account and terms permit. Do not invent sales, discounts, product claims, or commission values. Preserve affiliate links and required disclosures. Riya is a fictional AI character and must not claim personal product use.

## Remaining integration work

1. Wire queue jobs and click tracking into the dashboard/API.
2. Add official Meta/Pinterest publishing adapters after checking account access and permissions.
3. Add website publishing after identifying and inspecting the separate Vercel source repository.
4. Add opt-in scheduling/retries and a global pause switch.
5. Import official affiliate reports for earnings; never estimate sales from clicks.
