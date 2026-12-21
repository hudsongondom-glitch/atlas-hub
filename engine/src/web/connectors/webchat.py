"""Website chat bubble: a small chat button the business can put on its own website."""
from web.connectors.base import Connector


class WebChat(Connector):
    kind = "webchat"
    name = "Website chat bubble"
    icon = "💬"
    summary = "A chat button for your own website that answers visitors with the same knowledge."

    def page(self, slug, base_url):
        snippet = f'<script src="{base_url}/widget.js" data-business="{slug}" defer></script>'
        return {"snippet": snippet, "preview_url": f"/demo-site/{slug}"}
