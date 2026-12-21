"""Channels on the roadmap. They show as "coming soon" cards so businesses can see what is next."""
from web.connectors.base import Connector


class Messenger(Connector):
    kind = "messenger"
    name = "Facebook Messenger"
    icon = "📘"
    summary = "Answer messages to your Facebook page."
    available = False


class Instagram(Connector):
    kind = "instagram"
    name = "Instagram"
    icon = "📸"
    summary = "Answer direct messages on Instagram."
    available = False


class Sms(Connector):
    kind = "sms"
    name = "SMS"
    icon = "✉️"
    summary = "Reach customers who have a phone but no data bundle."
    available = False
    free = False
