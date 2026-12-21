"""What every connector looks like. A connector links one business to one channel, such as WhatsApp.

To add a channel later (Instagram, SMS...), make a new file in this folder with a class like the ones
next to it, and add it to ALL in __init__.py. The website picks it up by itself: the Connectors page,
its own setup page and the status lights all come from these few attributes and methods.
"""
from web import store


class Field:
    """One box the business fills in on the connector's setup page."""
    def __init__(self, name, label, help_text="", secret=False, placeholder=""):
        self.name, self.label, self.help_text, self.secret, self.placeholder = name, label, help_text, secret, placeholder


class Connector:
    kind = ""            # Short id used in web addresses, for example "whatsapp"
    name = ""            # What the business sees, for example "WhatsApp"
    icon = ""            # One emoji for the card
    summary = ""         # One sentence on the card
    available = True     # False shows a "coming soon" card
    fields = []          # Boxes to fill in. Secret ones are never shown again after saving
    free = True          # False if switching it on can cost money

    def status(self, slug):
        """off, testing or live."""
        return store.connector(slug, self.kind)["status"]

    def settings(self, slug):
        return store.connector(slug, self.kind)["settings"]

    def save(self, slug, form):
        """Keep what the business typed. Returns (worked?, message to show)."""
        return True, "Saved."

    def test(self, slug):
        """Check that the connection works. Returns (worked?, message to show)."""
        return True, "Everything looks fine."

    def turn_on(self, slug):
        """Returns (worked?, message to show)."""
        store.save_connector(slug, self.kind, status="live")
        return True, f"{self.name} is on."

    def turn_off(self, slug):
        store.save_connector(slug, self.kind, status="off")
        return True, f"{self.name} is off."

    def page(self, slug, base_url):
        """Extra values for this connector's setup page."""
        return {}
