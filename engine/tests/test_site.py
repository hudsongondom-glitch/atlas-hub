"""Tests for the demo website: sign-in, setup wizard, documents, knowledge, connectors and activity.
Free to run: a stand-in replaces the AI model, and everything is written to a throwaway folder."""
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

temp = Path(tempfile.mkdtemp())
os.environ["ATLAS_SITE_DB"] = str(temp / "site.sqlite3")
os.environ.pop("ACTIVE_CLIENT", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import packs

# Work on copies, so the real client packs, .env and database are never touched
shutil.copytree(packs.CLIENTS_DIR, temp / "clients")
packs.CLIENTS_DIR = temp / "clients"
import client   # noqa: E402
client.CLIENTS_DIR = packs.CLIENTS_DIR

from fastapi.testclient import TestClient   # noqa: E402

import ask   # noqa: E402
import docimport   # noqa: E402
from web import auth, envfile, store   # noqa: E402
from web import hours as opening_hours   # noqa: E402

auth.SECRET_FILE = temp / "site-secret.txt"
envfile.ENV_FILE = temp / ".env"
envfile.ENV_FILE.write_text("# my settings\nLLM_MODEL=gpt-4o\n", encoding="utf-8")


class FakeBot:
    """Stands in for the AI: repeats the question, and hands over when asked for a discount."""
    def __init__(self, slug):
        self.client = client.load(slug)

    def answer(self, question):
        if "discount" in question.lower():
            return next(iter(self.client["handover"]["message"].values()))
        return f"{self.client['name']} says: {question}"

    def is_handover(self, reply):
        return reply in self.client["handover"]["message"].values()


ask.bot_for = FakeBot
docimport.ask_model = lambda settings, existing, documents: ("## Do you sell paint?\n\nYes, 20 litres of white paint is USD 45.\n\n"
                                                              "## Do you deliver on Sundays?\n\nNo, only Monday to Saturday.")

from web.app import app   # noqa: E402

WIZARD = {"name": "Harare Hardware", "description": "a hardware shop in Avondale, Harare", "business_type": "hardware shop",
          "language": ["English", "Shona"], "other_languages": "", "hours_notes": "Closed on public holidays.",
          **{f"open_{d}": "08:00" for d in store.DAYS[:5]}, **{f"close_{d}": "17:00" for d in store.DAYS[:5]},
          "open_Saturday": "08:00", "close_Saturday": "13:00", "closed_Sunday": "on",
          "location": "12 Lomagundi Road", "prices": "Cement is USD 12 a bag.", "payment": "Cash and EcoCash", "delivery": "",
          "person": "a salesperson", "contact": "Call 0771 234 567", "currency": "", "strict": "no", "unknown": "Can I get a discount?",
          "extra_q": ["Do you cut timber"], "extra_a": ["Yes, for free."]}


def browser():
    return TestClient(app, follow_redirects=False)


def sign_up(who, name="Test User", email=None, password="password123"):
    return who.post("/signup", data={"name": name, "email": email or f"{name.split()[0].lower()}@example.com", "password": password})


def faq_text(slug):
    return (packs.CLIENTS_DIR / slug / "faq.md").read_text(encoding="utf-8")


TESTS = []


def check(name, actual, expected):
    TESTS.append((name, actual, expected))


# Public pages and sign-in
owner = browser()
check("The home page shows the live demo", ("Mufaro Motors" in owner.get("/").text, owner.get("/how-it-works").status_code), (True, 200))
check("The business area asks you to sign in", owner.get("/app").headers.get("location"), "/signin?next=/app")
check("A short password is refused", sign_up(owner, password="short").status_code, 400)
response = sign_up(owner, "Hudson Test")
check("Signing up goes straight to setup", response.headers.get("location"), "/app/setup")
check("The first account is the admin", store.user_by_email("hudson@example.com")["is_admin"], 1)
check("The password is stored scrambled", store.user_by_email("hudson@example.com")["password_hash"].startswith("$2"), True)
check("The same email can't sign up twice", sign_up(browser(), "Hudson Again", email="Hudson@example.com").status_code, 400)
other = browser()
check("A wrong password is refused", other.post("/signin", data={"email": "hudson@example.com", "password": "wrong-one"}).status_code, 400)
check("Sign-in never sends you to another website",
      other.post("/signin", data={"email": "hudson@example.com", "password": "password123", "next": "https://evil.example"}).headers.get("location"), "/app")
tampered = browser()
tampered.cookies.set(auth.COOKIE, owner.cookies.get(auth.COOKIE)[:-3] + "abc")
check("A changed cookie signs you out", tampered.get("/app").headers.get("location"), "/signin?next=/app")

# Setup wizard
missing = {**WIZARD, "contact": ""}
response = owner.post("/app/setup", data=missing)
check("The wizard asks for missing answers and creates nothing",
      (response.status_code, "How does a customer reach that person?" in response.text, (packs.CLIENTS_DIR / "harare-hardware").exists()), (400, True, False))
response = owner.post("/app/setup", data={**WIZARD, "open_Monday": "18:00"})
check("A closing time before the opening time is refused", (response.status_code, "must be later" in response.text), (400, True))
response = owner.post("/app/setup", data=WIZARD)
check("The wizard creates a client pack with no mistakes", (response.headers.get("location"), packs.problems("harare-hardware")), ("/app/documents", []))
faq = faq_text("harare-hardware")
check("Opening hours from the table are written as a sentence",
      "Monday to Friday 8am to 5pm, Saturday 8am to 1pm, closed on Sunday. Closed on public holidays." in faq, True)
check("Extra questions from the wizard are in the FAQ", "## Do you cut timber?" in faq, True)
check("The opening hours are saved for after-hours counting", json.loads(store.business("harare-hardware")["hours"])["Saturday"], ["08:00", "13:00"])
owner.post("/app/setup", data=WIZARD)
check("A second business with the same name gets its own folder", (packs.CLIENTS_DIR / "harare-hardware-2").is_dir(), True)
owner.post("/app/switch/harare-hardware")

# Documents
response = owner.post("/app/documents", files={"files": ("bad.exe", b"MZ", "application/octet-stream")})
check("Files the importer can't read are refused", (response.status_code, "I can read" in owner.get("/app/documents").text), (303, True))
check("...and nothing is drafted", (packs.CLIENTS_DIR / "harare-hardware" / "faq-import.md").exists(), False)
response = owner.post("/app/documents", files={"files": ("prices.txt", b"Paint 20 litres USD 45", "text/plain")})
check("Documents become draft questions, not FAQ answers yet",
      ((packs.CLIENTS_DIR / "harare-hardware" / "faq-import.md").exists(), "paint" in faq_text("harare-hardware")), (True, False))
check("The draft questions are shown with tick boxes", owner.get("/app/documents").text.count('name="pick"'), 2)
owner.post("/app/documents/add", data={"pick": ["0"], "q0": "Do you sell paint?", "a0": "Yes, 20 litres of white paint is USD 45."})
faq = faq_text("harare-hardware")
check("Only the ticked questions are added", ("## Do you sell paint?" in faq, "Sundays" in faq), (True, False))
check("The document step is ticked off", store.business("harare-hardware")["docs_done"], 1)

# Try your assistant
reply = owner.post("/api/ask", json={"message": "Do you sell paint?"}).json()
check("The Try page answers for the signed-in business", reply["reply"], "Harare Hardware says: Do you sell paint?")
check("A discount question is passed to a person", owner.post("/api/ask", json={"message": "Can I get a discount?"}).json()["handover"], True)
check("Trying is ticked off, but not counted as customer activity", (store.business("harare-hardware")["tested"], store.activity("harare-hardware")["total"]), (1, 0))
check("An empty message is refused", owner.post("/api/ask", json={"message": "  "}).status_code, 400)

# Knowledge
cards = packs.read_faq(packs.CLIENTS_DIR / "harare-hardware" / "faq.md")
owner.post("/app/knowledge", data={"action": "save", "index": "0", "question": cards[0]["question"], "answer": "Open every day <script>alert(1)</script>"})
page = owner.get("/app/knowledge").text
check("Edits are saved, and HTML in them is shown as text", ("Open every day" in faq_text("harare-hardware"), "<script>alert(1)" in page), (True, False))
owner.post("/app/knowledge", data={"action": "add", "question": "Do you sell nails?", "answer": ""})
check("A question without an answer is refused", "nails" in faq_text("harare-hardware"), False)
owner.post("/app/knowledge", data={"action": "delete", "index": "0"})
check("Deleting removes the question", cards[0]["question"] in faq_text("harare-hardware"), False)
check("The title at the top of the FAQ is kept", faq_text("harare-hardware").startswith("# Harare Hardware"), True)

# Opening hours and after-hours counting
harare = ZoneInfo("Africa/Harare")
hours = {"Monday": ["08:00", "17:00"]}
check("Open on Monday at 10am, closed at 6pm and on Sunday",
      [store.is_open(hours, datetime(2027, 1, 4, h, 0, tzinfo=harare)) for h in (10, 18)] + [store.is_open(hours, datetime(2027, 1, 3, 10, tzinfo=harare))],
      [True, False, False])
check("No saved hours never counts as after hours", store.is_open({}, datetime(2027, 1, 3, 3, tzinfo=harare)), True)
check("Hours as a sentence", opening_hours.as_text({"Monday": ["08:30", "17:00"], "Tuesday": ["08:30", "17:00"]}),
      "Monday to Tuesday 8:30am to 5pm, closed on Wednesday to Sunday.")
owner.post("/app/hours", data={"open_Monday": "8am", "close_Monday": "17:00"})
check("A time written the wrong way is refused", json.loads(store.business("harare-hardware")["hours"])["Monday"], ["08:00", "17:00"])

# Connectors: website bubble
stranger = browser()
check("The bubble is off until the business switches it on", stranger.post("/api/widget/harare-hardware", json={"message": "Hi"}).status_code, 404)
owner.post("/app/connectors/webchat/on")
response = stranger.post("/api/widget/harare-hardware", json={"message": "Do you sell paint?"})
check("Once on, any website can use the bubble", (response.status_code, response.headers.get("access-control-allow-origin")), (200, "*"))
check("Bubble messages count as customer activity", store.activity("harare-hardware")["per_channel"], {"webchat": 1})
check("The snippet points at this site", "/widget.js&#34; data-business=&#34;harare-hardware&#34;" in owner.get("/app/connectors/webchat").text, True)

# Connectors: real WhatsApp
owner.post("/app/connectors/whatsapp/save", data={"phone_number_id": "+263 77", "token": "EAAsecret"})
check("A phone number instead of the number ID is refused", "WHATSAPP_PHONE_NUMBER_ID" in envfile.ENV_FILE.read_text(), False)
owner.post("/app/connectors/whatsapp/save", data={"phone_number_id": "1234567890", "token": "EAAsecret", "app_secret": "s3cret", "verify_token": "made-up"})
env = envfile.read()
with store.connect() as db:
    stored = json.dumps([dict(r) for r in db.execute("SELECT * FROM connectors")])
check("Meta secrets go to .env and never to the database", (env.get("WHATSAPP_TOKEN"), "EAAsecret" in stored, env.get("LLM_MODEL")), ("EAAsecret", False, "gpt-4o"))
check("Saved secrets are never shown on the page", "EAAsecret" in owner.get("/app/connectors/whatsapp").text, False)
owner.post("/app/connectors/whatsapp/on")
check("Switching WhatsApp on makes it answer for this business", (envfile.read()["ACTIVE_CLIENT"], store.connector("harare-hardware", "whatsapp")["status"]),
      ("harare-hardware", "live"))
check("Comments in .env are kept", envfile.ENV_FILE.read_text().startswith("# my settings"), True)

# Other people's businesses
sign_up(other, "Tendai Moyo")
check("A second account is not an admin, and can't open the admin page", (store.user_by_email("tendai@example.com")["is_admin"], other.get("/admin").status_code), (0, 404))
other.post("/app/switch/harare-hardware")
check("Nobody can switch to someone else's business", other.get("/app").headers.get("location"), "/app/setup")
check("...or see its sample page", other.get("/demo-site/harare-hardware").status_code in (303, 404), True)
check("The admin sees every client pack, including ones made with bot.ps1", all(n in owner.get("/admin").text for n in ("Mufaro Motors", "Most Relocation", "Harare Hardware")), True)
owner.post("/admin/open/mufaro-motors")
check("Opening a bot.ps1 client links it to the admin", (store.business("mufaro-motors")["owner_id"], "Mufaro Motors" in owner.get("/app").text), (1, True))

shutil.rmtree(temp, ignore_errors=True)
passed = 0
for name, actual, expected in TESTS:
    ok = actual == expected
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'} | {name}")
    if not ok:
        print(f"       expected {expected} but got {actual}")
print(f"\n{passed}/{len(TESTS)} passed")
sys.exit(0 if passed == len(TESTS) else 1)
