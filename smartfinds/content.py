"""Free, local content generation helpers; no external API calls."""
import re
DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."

def hashtags(category):
    words = re.sub(r"[^A-Za-z0-9 ]", "", category or "Deals").split()
    tag = "".join(w.title() for w in words) or "Finds"
    return ["#SmartFindsHub", "#AmazonFinds", "#" + tag]

def make_social_copy(product, locale="en-IN"):
    title = str(product.get("title", "")).strip()
    category = str(product.get("category", "Everyday Finds")).strip()
    facts = str(product.get("notes", "")).strip()
    if not title:
        raise ValueError("Product title is required")
    caption = (f"Looking for ideas in {category.lower()}? Take a closer look at {title}. "
               "Check the listing for current specifications, price, availability, and seller details.")
    if facts:
        caption += "\\n\\nDetails to verify: " + facts
    caption += "\\n\\n" + DISCLOSURE
    return {
        "title": title[:100],
        "caption": caption[:2200],
        "pinterest_description": caption[:800],
        "hashtags": hashtags(category),
        "locale": locale,
        "disclosure": DISCLOSURE,
        "review_required": True,
        "claim_safety": "No first-hand use, performance, discount, or ranking claims are generated."
    }
