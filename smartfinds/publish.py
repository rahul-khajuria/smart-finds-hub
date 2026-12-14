"""Publishing adapter contracts.

Adapters intentionally fail closed until an official API integration is configured
and the account has the required permissions. No browser automation or scraping.
"""
class PublishingDisabled(RuntimeError):
    pass

class BaseAdapter:
    platform = "base"
    def capability(self):
        return {"platform": self.platform, "available": False, "reason": "No official API credentials/adapter configured"}
    def publish(self, payload):
        raise PublishingDisabled(self.capability()["reason"])

class WebsiteAdapter(BaseAdapter):
    platform = "website"

class FacebookAdapter(BaseAdapter):
    platform = "facebook"

class InstagramAdapter(BaseAdapter):
    platform = "instagram"

class PinterestAdapter(BaseAdapter):
    platform = "pinterest"

def adapter_for(platform):
    adapters = {a.platform:a for a in (WebsiteAdapter(),FacebookAdapter(),InstagramAdapter(),PinterestAdapter())}
    if platform not in adapters:
        raise ValueError("Unsupported platform")
    return adapters[platform]
