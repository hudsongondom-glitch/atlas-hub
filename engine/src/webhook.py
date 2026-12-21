"""WhatsApp webhook: Meta calls this address for every message, and the bot's reply goes back through the Cloud API."""
import hashlib
import hmac
import json
import os
from collections import deque

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

from ask import answer
from client import CLIENT   # Importing client also loads the .env file

GRAPH_URL = "https://graph.facebook.com/v27.0"


def setting(name):
    """Read a required setting, and stop with a clear message if it is missing."""
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"Missing setting '{name}'. Add it to your .env file (see .env.example).")
    return value


TOKEN = setting("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = setting("WHATSAPP_PHONE_NUMBER_ID")
APP_SECRET = setting("WHATSAPP_APP_SECRET")
VERIFY_TOKEN = setting("WHATSAPP_VERIFY_TOKEN")

TEXT_ONLY = CLIENT["whatsapp"]["text_only"]
ERROR_REPLY = CLIENT["whatsapp"]["error"]

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)   # No public documentation pages
seen_ids = deque(maxlen=1000)   # The last 1000 message IDs. Meta can send the same message twice


@app.get("/webhook")
def verify(request: Request):
    """Meta calls this once, when you save the callback URL, to check that the address is yours."""
    params = request.query_params
    token_ok = hmac.compare_digest(params.get("hub.verify_token", "").encode(), VERIFY_TOKEN.encode())
    if params.get("hub.mode") == "subscribe" and token_ok:
        return PlainTextResponse(params.get("hub.challenge", ""))
    raise HTTPException(status_code=403)


@app.post("/webhook")
async def receive(request: Request, background: BackgroundTasks):
    """Accept messages from Meta. Replies are written in the background, so Meta gets its 200 straight away."""
    body = await request.body()
    if not signature_ok(body, request.headers.get("X-Hub-Signature-256", "")):
        raise HTTPException(status_code=403)

    for message in read_messages(json.loads(body)):
        if message["id"] in seen_ids:
            continue
        seen_ids.append(message["id"])
        print("Message received")
        background.add_task(handle, message)
    return {"status": "ok"}


def signature_ok(body, header):
    """Only Meta knows our app secret, so only Meta can produce a matching signature for this exact body."""
    expected = "sha256=" + hmac.new(APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header.encode())   # compare_digest = a comparison that leaks no timing hints


def read_messages(payload):
    """Return the customer messages for our number. Delivery and read updates have no 'messages', so they drop out."""
    messages = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if value.get("metadata", {}).get("phone_number_id") == PHONE_NUMBER_ID:
                messages += value.get("messages", [])
    return messages


def handle(message):
    """Write the reply to one message and send it. Logs never contain phone numbers or message text."""
    sender = message.get("from")
    if not sender:   # WhatsApp users with a username can hide their number. Not supported in this demo
        print("Skipped a message without a phone number")
        return
    if message.get("type") == "text":
        try:
            reply = answer(message["text"]["body"])
        except Exception as error:
            print(f"The bot failed: {type(error).__name__}")
            reply = ERROR_REPLY
        else:
            record(reply)
    elif message.get("type") == "reaction":   # A thumbs-up needs no reply
        return
    else:
        reply = TEXT_ONLY
    send(sender, reply)


def record(reply):
    """Count the message for the website's Activity page. Only a count: no phone number, no text. Never stops a reply."""
    try:
        from web import store
        handover = reply in CLIENT["handover"]["message"].values() or CLIENT["handover"]["person"].split()[-1].lower() in reply.lower()
        store.record(CLIENT["slug"], "whatsapp", handover)
    except Exception as error:
        print(f"Could not count the message: {type(error).__name__}")


def send(to, text):
    """Send one WhatsApp text message through the Cloud API."""
    try:
        response = httpx.post(
            f"{GRAPH_URL}/{PHONE_NUMBER_ID}/messages",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"messaging_product": "whatsapp", "recipient_type": "individual", "to": f"+{to.lstrip('+')}", "type": "text", "text": {"body": text}},
            timeout=20,
        )
    except httpx.HTTPError as error:
        print(f"Could not reach Meta: {type(error).__name__}")
        return
    if response.is_success:
        print("Reply sent")
    else:
        print(f"Meta refused the reply: HTTP {response.status_code}, error code {error_code(response)}")
        if response.status_code == 401:
            print("The access token has probably expired. Generate a new one, update .env and restart.")


def error_code(response):
    """Meta's own error code, which is more specific than the HTTP status."""
    try:
        return response.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return "unknown"
