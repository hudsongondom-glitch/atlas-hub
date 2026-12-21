import os
import sys
import threading

import chromadb
from openai import OpenAI

import client as packs_loader
from client import get
from ingest import DB_DIR, collection_name, ensure_index
from prompts import HANDOVER, answer_prompt, search_prompt

# The provider comes from .env, which client.py has already loaded. A client pack can choose its own models
BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
DEFAULT_MODEL = os.getenv("LLM_MODEL", "gpt-4o")
KEY_VAR = os.getenv("LLM_API_KEY_VAR", "OpenAI_Learn")   # The NAME of the variable holding the key, not the key itself

_shared = {}
_lock = threading.Lock()


def shared():
    """The AI connection and the search database, opened once and shared by every client.
    Opening the database per message crashes when two customers ask at the same time."""
    with _lock:
        if not _shared:
            if not os.getenv(KEY_VAR):
                raise SystemExit(f"No API key found. Set the environment variable '{KEY_VAR}'.")
            _shared["ai"] = OpenAI(base_url=BASE_URL, api_key=os.environ[KEY_VAR])
            _shared["db"] = chromadb.PersistentClient(path=DB_DIR)
        return _shared["ai"], _shared["db"]


class Bot:
    """Everything needed to answer for one business: its settings, its two prompts and its search index."""

    def __init__(self, settings):
        self.client = settings
        self.answer_model = get(settings, "model.answer", DEFAULT_MODEL)
        self.search_model = get(settings, "model.search", DEFAULT_MODEL)
        self.search_rules = search_prompt(settings)
        self.rules = answer_prompt(settings)
        ai, db = shared()
        ensure_index(db, settings)
        self.collection = db.get_collection(collection_name(settings))
        self.ai = ai

    def chat(self, model, system, user):
        """One request to the model, through the OpenAI-compatible Chat Completions API."""
        response = self.ai.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return response.choices[0].message.content.strip()

    def prepare(self, question):
        """Return the message's language, whether it is about the customer's own case, and English search queries."""
        lines = [line.strip() for line in self.chat(self.search_model, self.search_rules, question).splitlines() if line.strip()]
        language = self.client["languages"][0]
        if lines and lines[0] in self.client["languages"]:
            language = lines.pop(0)
        personal = False
        if self.client["strict_mode"]:   # Anything other than a clear "general" counts as personal, to be on the safe side
            personal = not (lines and lines.pop(0).lower() == "general")
        return language, personal, lines or [question]   # No queries came back? Search with the original words

    def search(self, queries, n=5):
        """Return the n closest FAQ cards for each query, without duplicates."""
        results = self.collection.query(query_texts=queries, n_results=n)["documents"]
        return list(dict.fromkeys(card for cards in results for card in cards))   # dict.fromkeys = remove duplicates, keep the order

    def handover(self, language):
        """The client's fixed handover message, in the customer's language if there is one."""
        messages = self.client["handover"]["message"]
        return messages.get(language) or next(iter(messages.values()))

    def is_handover(self, reply):
        """True if the reply is one of the client's fixed handover messages."""
        return reply in self.client["handover"]["message"].values()

    def answer(self, question):
        """Search in English, because the local search model is weak in other languages, then answer the original message."""
        language, personal, queries = self.prepare(question)
        if personal:
            return self.handover(language)   # Strict mode: the model never gets to answer a question about someone's own case
        cards = "\n\n".join(self.search(queries))
        reply = self.chat(self.answer_model, self.rules, f"FAQ cards:\n{cards}\n\nReply in: {language}\n\nCustomer's message:\n{question}")
        return self.handover(language) if self.client["strict_mode"] and HANDOVER in reply else reply


_bots = {}   # slug -> (files' last-change times, Bot)


def pack_stamp(slug):
    """When the client's settings and FAQ last changed. A new stamp means the bot must be rebuilt."""
    folder = packs_loader.CLIENTS_DIR / slug
    return tuple((folder / name).stat().st_mtime_ns if (folder / name).exists() else 0 for name in ("client.yaml", "faq.md"))


def bot_for(slug):
    """The bot for one business, by its folder name. Rebuilt by itself after its client.yaml or faq.md changes."""
    stamp = pack_stamp(slug)
    with _lock:
        cached = _bots.get(slug)
    if cached and cached[0] == stamp:
        return cached[1]
    bot = Bot(packs_loader.load(slug))
    with _lock:
        _bots[slug] = (stamp, bot)
    return bot


def answer(question):
    """Answer for the active client (ACTIVE_CLIENT in .env). Used by the chat screen, WhatsApp and the tests."""
    return bot_for(packs_loader.CLIENT["slug"]).answer(question)


def __getattr__(name):
    """ANSWER_MODEL and SEARCH_MODEL of the active client, for older code that imports them."""
    if name in ("ANSWER_MODEL", "SEARCH_MODEL"):
        return getattr(bot_for(packs_loader.CLIENT["slug"]), name.lower())
    raise AttributeError(f"module 'ask' has no attribute '{name}'")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # Lets Windows print emoji in replies
    print(answer(input("Ask a question: ")))
