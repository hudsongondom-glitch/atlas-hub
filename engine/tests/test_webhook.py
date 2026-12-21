"""Webhook tests with fake Meta messages. Free to run: they never call OpenAI or Meta."""
import hashlib
import hmac
import json
import os
import sys
from pathlib import Path

os.environ.update(WHATSAPP_TOKEN="test-token", WHATSAPP_PHONE_NUMBER_ID="111", WHATSAPP_APP_SECRET="test-secret", WHATSAPP_VERIFY_TOKEN="test-verify")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi.testclient import TestClient

import webhook

sent = []                                                    # Replies land here instead of going to Meta
webhook.send = lambda to, text: sent.append((to, text))
webhook.answer = lambda question: f"answer to: {question}"   # Stand-in for the real bot
webhook.record = lambda reply: None                          # Don't count test messages on the website
client = TestClient(webhook.app)


def post(value, secret="test-secret"):
    """Send a fake Meta message, signed the way Meta signs real ones. Returns the status code and any replies."""
    sent.clear()
    body = json.dumps({"object": "whatsapp_business_account", "entry": [{"changes": [{"field": "messages", "value": value}]}]}).encode()
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    status = client.post("/webhook", content=body, headers={"X-Hub-Signature-256": signature}).status_code
    return status, list(sent)


def value(message_id, number_id="111", **message):
    return {"metadata": {"phone_number_id": number_id}, "messages": [{"from": "15550001111", "id": message_id, **message}]}


def verify(token):
    response = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": token, "hub.challenge": "12345"})
    return response.status_code, response.text


def broken_bot():
    original, webhook.answer = webhook.answer, lambda question: 1 / 0
    result = post(value("m-broken", type="text", text={"body": "Hi"}))
    webhook.answer = original
    return result


text = {"type": "text", "text": {"body": "Imarii tuk-tuk?"}}
reply = [("15550001111", "answer to: Imarii tuk-tuk?")]

TESTS = [   # (what is checked, actual result, expected result)
    ("Correct verify token returns the challenge", verify("test-verify"), (200, "12345")),
    ("Wrong verify token is refused", verify("wrong")[0], 403),
    ("Text message gets an answer", post(value("m1", **text)), (200, reply)),
    ("Same message again gets no second answer", post(value("m1", **text)), (200, [])),
    ("Wrong signature is refused", post(value("m2", **text), secret="wrong"), (403, [])),
    ("Missing signature is refused", client.post("/webhook", content=b"{}").status_code, 403),
    ("Message for another number is ignored", post(value("m3", number_id="999", **text)), (200, [])),
    ("Voice note gets the 'please type' reply", post(value("m4", type="audio")), (200, [("15550001111", webhook.TEXT_ONLY)])),
    ("Reaction gets no reply", post(value("m5", type="reaction")), (200, [])),
    ("Delivery update gets no reply", post({"metadata": {"phone_number_id": "111"}, "statuses": [{"status": "read"}]}), (200, [])),
    ("Sender without a phone number is skipped", post({"metadata": {"phone_number_id": "111"}, "messages": [{"id": "m6", **text}]}), (200, [])),
    ("Bot failure sends an apology", broken_bot(), (200, [("15550001111", webhook.ERROR_REPLY)])),
]

passed = 0
for name, actual, expected in TESTS:
    ok = actual == expected
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'} | {name}")
    if not ok:
        print(f"       expected {expected} but got {actual}")
print(f"\n{passed}/{len(TESTS)} passed")
sys.exit(0 if passed == len(TESTS) else 1)
