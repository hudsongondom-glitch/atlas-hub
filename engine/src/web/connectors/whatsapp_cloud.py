"""WhatsApp with Meta's free test number: real messages to and from real phones.

Behind it is the same webhook as  .\\bot.ps1 whatsapp. The four Meta settings are secrets, so they are written
only to engine/.env, never to the website's database or the repository. Meta's test number serves one
business at a time, so switching it on for one business switches it off for the others.
"""
import re

import httpx

from web import envfile, store
from web.connectors.base import Connector, Field

GRAPH_URL = "https://graph.facebook.com/v27.0"
KEYS = {"phone_number_id": "WHATSAPP_PHONE_NUMBER_ID", "token": "WHATSAPP_TOKEN",
        "app_secret": "WHATSAPP_APP_SECRET", "verify_token": "WHATSAPP_VERIFY_TOKEN"}


class WhatsAppCloud(Connector):
    kind = "whatsapp"
    name = "WhatsApp (real test number)"
    icon = "🟢"
    summary = "Real WhatsApp messages through Meta's free test number. Needs a Meta developer app."
    fields = [
        Field("phone_number_id", "Phone number ID", "In the Meta App Dashboard: WhatsApp > API Setup, under the test number. Only digits.", placeholder="123456789012345"),
        Field("token", "Access token", "The permanent system user token from the user guide. Starts with EAA.", secret=True),
        Field("app_secret", "App secret", "App settings > Basic > App secret > Show.", secret=True),
        Field("verify_token", "Verify token", "Any password you make up. Meta sends it back to prove a call is really from Meta.", secret=True),
    ]

    def saved(self):
        """Which of the four settings are already in .env (True/False each), without showing their values."""
        env = envfile.read()
        return {field: bool(env.get(key)) for field, key in KEYS.items()}

    def save(self, slug, form):
        values = {KEYS[f.name]: (form.get(f.name) or "").strip() for f in self.fields}
        values = {k: v for k, v in values.items() if v}   # An empty secret box means "keep the saved one"
        number_id = values.get("WHATSAPP_PHONE_NUMBER_ID")
        if number_id and not re.fullmatch(r"\d{6,20}", number_id):
            return False, "The phone number ID should be only digits. It is not the phone number itself: copy it from WhatsApp > API Setup."
        if any(re.search(r"\s", v) for v in values.values()):
            return False, "One of the boxes has a space in it. Copy the value again without spaces."
        if not values:
            return False, "Nothing to save: all boxes were empty."
        envfile.update(values)
        store.save_connector(slug, self.kind, status=self.status(slug) if self.status(slug) != "off" else "testing")
        missing = [f.label for f in self.fields if not self.saved()[f.name]]
        if missing:
            return True, f"Saved in engine\\.env. Still needed: {', '.join(missing)}."
        return True, "Saved in engine\\.env. Now press Test connection."

    def test(self, slug):
        env = envfile.read()
        missing = [f.label for f in self.fields if not env.get(KEYS[f.name])]
        if missing:
            return False, f"Fill in and save these first: {', '.join(missing)}."
        try:
            response = httpx.get(f"{GRAPH_URL}/{env['WHATSAPP_PHONE_NUMBER_ID']}", params={"fields": "display_phone_number,verified_name"},
                                 headers={"Authorization": f"Bearer {env['WHATSAPP_TOKEN']}"}, timeout=15)
        except httpx.HTTPError as error:
            return False, f"Could not reach Meta ({type(error).__name__}). Check your internet connection."
        if response.status_code == 401:
            return False, "Meta says the access token is wrong or has expired. Make a new one (see the user guide) and save it here."
        if not response.is_success:
            return False, f"Meta refused the check (HTTP {response.status_code}). Check that the phone number ID belongs to the same app as the token."
        data = response.json()
        number = data.get("display_phone_number", "")
        store.save_connector(slug, self.kind, settings={"display_number": number, "verified_name": data.get("verified_name", "")})
        return True, f"Connected to Meta. Your test number is {number}."

    def turn_on(self, slug):
        env = envfile.read()
        if not all(env.get(key) for key in KEYS.values()):
            return False, "Save all four Meta settings and test the connection first."
        for other in store.connectors_with_status(self.kind, "live"):
            if other != slug:
                store.save_connector(other, self.kind, status="testing")
        envfile.update({"ACTIVE_CLIENT": slug})
        store.save_connector(slug, self.kind, status="live")
        return True, "WhatsApp now answers for this business. Start it on your laptop with  .\\bot.ps1 whatsapp  (leave that window open)."

    def page(self, slug, base_url):
        number_id = envfile.read().get(KEYS["phone_number_id"], "")   # Not a secret, so it can be shown again
        return {"saved": self.saved(), "settings": self.settings(slug), "values": {"phone_number_id": number_id}}
