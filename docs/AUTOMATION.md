# Local automation architecture

## Current phase coverage

- Product intake: manual form and CSV import in the local dashboard.
- Content: deterministic copy templates; no paid LLM/API calls.
- Review: product copy is marked for review; approval never auto-publishes.
- Video: `scripts/render_video.py` creates a vertical MP4 locally with FFmpeg and eSpeak NG. It uses the supplied Riya portrait as a static visual. This is not talking-head lip-sync.
- Queue: `smartfinds/queue.py` provides SQLite review/publishing job primitives.
- Analytics: `smartfinds/analytics.py` stores first-party outbound click events. Amazon purchases/commissions must come from official Associates reports, not inferred from clicks.

## Local video prerequisites

Install FFmpeg and eSpeak NG on the machine doing rendering. Keep the approved Riya portrait and product images locally; confirm you have rights to use product images. Example:

```bash
python scripts/render_video.py --title "A useful kitchen find" --script "Here is a product worth checking..." --product-image assets/product.jpg --avatar assets/riya.png --output output/product.mp4
```

The pipeline is intentionally offline. It has no monthly fee, but uses local CPU time and creates no realistic mouth movement. Higher-quality generative lip-sync typically requires substantial local GPU resources or a third-party service; neither is silently enabled.

## Publishing adapters

Publishing must remain behind explicit per-platform configuration and review. Trial/sandbox access, app review, professional-account requirements, and platform policies can block public publishing. Do not mark a job published until the platform returns a real post ID and public permalink. Never store access tokens in Git.

## Next integration steps

1. Wire the queue into the dashboard and worker.
2. Add official Meta/Pinterest publishing adapters with capability checks and safe dry-run mode.
3. Add the website publishing adapter after inspecting the separate Vercel site's source repository.
4. Add opt-in scheduling and retries, with a global pause switch.
5. Import official affiliate reports for earnings; never estimate sales from click counts.
