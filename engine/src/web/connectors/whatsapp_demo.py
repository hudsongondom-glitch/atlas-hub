"""WhatsApp, demo mode: a pretend phone on the screen. Free, and needs no Meta account.

Good for showing a shop owner what their customers will see, before anything real is connected.
"""
from web import store
from web.connectors.base import Connector


class WhatsAppDemo(Connector):
    kind = "whatsapp-demo"
    name = "WhatsApp (demo phone)"
    icon = "📱"
    summary = "See exactly what your customers will see on WhatsApp, on a pretend phone. No Meta account needed."

    def turn_on(self, slug):
        store.save_connector(slug, self.kind, status="testing")
        return True, "The demo phone is ready. Type a message as if you were a customer."
