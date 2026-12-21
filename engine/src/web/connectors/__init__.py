"""All connectors, in the order the Connectors page shows them."""
from web.connectors.coming_soon import Instagram, Messenger, Sms
from web.connectors.webchat import WebChat
from web.connectors.whatsapp_cloud import WhatsAppCloud
from web.connectors.whatsapp_demo import WhatsAppDemo

ALL = [WhatsAppDemo(), WhatsAppCloud(), WebChat(), Messenger(), Instagram(), Sms()]
BY_KIND = {c.kind: c for c in ALL}
