"""Tests for telling Meta the new tunnel address. Free to run: Meta is replaced by a fake, so nothing goes online."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import httpx

import manage

SETTINGS = {"WHATSAPP_APP_SECRET": "test-secret", "WHATSAPP_VERIFY_TOKEN": "test-verify"}
ADDRESS = "https://new-words.trycloudflare.com/webhook"
calls = []


def fake_meta(*answers):
    """Make httpx.post return these answers in turn. An exception in the list is raised instead, like a network error."""
    queue = list(answers)

    def post(url, **kwargs):
        calls.append((url, kwargs))
        answer = queue.pop(0) if queue else queue_end
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer[0], json=answer[1], request=httpx.Request("POST", url))
    queue_end = (500, {})
    calls.clear()
    manage.httpx.post = post


def update():
    return manage.update_meta_address(SETTINGS, "123", ADDRESS, tries=3, wait=0)


fake_meta((200, {"success": True}))
accepted = update()
url, sent = calls[0]
right_request = (url.endswith("/123/subscriptions") and sent["data"]["callback_url"] == ADDRESS and sent["data"]["verify_token"] == "test-verify"
                 and sent["data"]["object"] == "whatsapp_business_account" and sent["data"]["fields"] == "messages"
                 and sent["headers"]["Authorization"] == "Bearer 123|test-secret")

fake_meta((400, {"error": {"message": "Callback verification failed"}}), httpx.ConnectError("no network"), (200, {"success": True}))
accepted_after_retries = update()
retries = len(calls)

fake_meta((400, {"error": {"message": "Callback verification failed"}}))
refused = update()

TESTS = [
    ("Meta accepts the new address", accepted, True),
    ("The request has the address, verify token and app token", right_request, True),
    ("A slow new tunnel is retried until Meta accepts it", (accepted_after_retries, retries), (True, 3)),
    ("Gives up after the last try, so the copy-paste steps are shown", (refused, len(calls)), (False, 3)),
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
