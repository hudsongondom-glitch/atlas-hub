"""Tests for answering for several businesses in one program (needed by the website). Free to run: no AI model and no internet."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
os.environ["ACTIVE_CLIENT"] = "mufaro-motors"
os.environ.setdefault("OpenAI_Learn", "not-used")

import ask


class FakeCollection:
    def __init__(self, name):
        self.name, self.metadata, self.cards = name, {}, []

    def add(self, ids, documents, metadatas):
        self.cards = documents

    def count(self):
        return len(self.cards)

    def query(self, query_texts, n_results):
        return {"documents": [self.cards[:n_results] for _ in query_texts]}


class FakeDb:
    """Stands in for ChromaDB. Counts how often an index is built."""
    def __init__(self):
        self.collections, self.builds = {}, 0

    def list_collections(self):
        return list(self.collections.values())

    def delete_collection(self, name):
        del self.collections[name]

    def create_collection(self, name, metadata):
        self.builds += 1
        self.collections[name] = FakeCollection(name)
        self.collections[name].metadata = metadata
        return self.collections[name]

    def get_collection(self, name):
        return self.collections[name]


class FakeAi:
    """Stands in for the AI model: the search call returns 'English' + the question, the answer call names the business it was told about."""
    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, model, messages):
        system, user = messages[0]["content"], messages[1]["content"]
        if "Output format" in system:
            text = "English\ngeneral\n" + user
        else:
            text = "Reply for: " + system.split("\n")[0]
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


db = FakeDb()
ask._shared.update(ai=FakeAi(), db=db)

mufaro = ask.bot_for("mufaro-motors")
most = ask.bot_for("most-relocation")
builds_after_two = db.builds
again = ask.bot_for("mufaro-motors")

# A changed FAQ must give a fresh bot. Touch the file's time only; its text stays the same
faq = mufaro.client["folder"] / "faq.md"
old = faq.stat()
os.utime(faq, ns=(old.st_atime_ns, old.st_mtime_ns + 1_000_000_000))
try:
    rebuilt = ask.bot_for("mufaro-motors")
finally:
    os.utime(faq, ns=(old.st_atime_ns, old.st_mtime_ns))

TESTS = [
    ("Each business gets its own bot", (mufaro.client["slug"], most.client["slug"]), ("mufaro-motors", "most-relocation")),
    ("Each business has its own search index", sorted(db.collections), ["faq_most-relocation", "faq_mufaro-motors"]),
    ("Asking again reuses the same bot", (again is mufaro, db.builds), (True, builds_after_two)),
    ("A changed FAQ gives a fresh bot", rebuilt is not mufaro, True),
    ("Replies come from the right business", ("Mufaro" in mufaro.answer("Hi"), "Most" in most.answer("Hi"), "Mufaro" in most.answer("Hi")), (True, True, False)),
    ("The active client still works the old way", "Mufaro" in ask.answer("How much is a tuk-tuk?"), True),
    ("The handover check knows the fixed messages", (most.is_handover(next(iter(most.client["handover"]["message"].values()))), most.is_handover("Hello")), (True, False)),
    ("An unknown business stops with a plain message", None, None),
]
try:
    ask.bot_for("no-such-shop")
    TESTS[-1] = (TESTS[-1][0], "no error", "stopped")
except SystemExit as error:
    TESTS[-1] = (TESTS[-1][0], "was not found" in str(error), True)

passed = 0
for name, actual, expected in TESTS:
    ok = actual == expected
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'} | {name}")
    if not ok:
        print(f"       expected {expected} but got {actual}")
print(f"\n{passed}/{len(TESTS)} passed")
sys.exit(0 if passed == len(TESTS) else 1)
