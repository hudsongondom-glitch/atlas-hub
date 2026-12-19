import os
import sys

import chromadb
from openai import OpenAI

from client import CLIENT, get
from ingest import COLLECTION, DB_DIR, ensure_index
from prompts import HANDOVER, answer_prompt, search_prompt

# The provider comes from .env, which client.py has already loaded. A client pack can choose its own models
BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
DEFAULT_MODEL = os.getenv("LLM_MODEL", "gpt-4o")
KEY_VAR = os.getenv("LLM_API_KEY_VAR", "OpenAI_Learn")   # The NAME of the variable holding the key, not the key itself
ANSWER_MODEL = get(CLIENT, "model.answer", DEFAULT_MODEL)
SEARCH_MODEL = get(CLIENT, "model.search", DEFAULT_MODEL)

if not os.getenv(KEY_VAR):
    raise SystemExit(f"No API key found. Set the environment variable '{KEY_VAR}'.")
client = OpenAI(base_url=BASE_URL, api_key=os.environ[KEY_VAR])
db = chromadb.PersistentClient(path=DB_DIR)   # Opened once and shared: opening it per message crashes when two customers ask at the same time
ensure_index(db)

SEARCH_RULES = search_prompt(CLIENT)
RULES = answer_prompt(CLIENT)


def chat(model, system, user):
    """One request to the model, through the OpenAI-compatible Chat Completions API."""
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    return response.choices[0].message.content.strip()


def prepare(question):
    """Return the message's language, whether it is about the customer's own case, and English search queries."""
    lines = [line.strip() for line in chat(SEARCH_MODEL, SEARCH_RULES, question).splitlines() if line.strip()]
    language = CLIENT["languages"][0]
    if lines and lines[0] in CLIENT["languages"]:
        language = lines.pop(0)
    personal = False
    if CLIENT["strict_mode"]:   # Anything other than a clear "general" counts as personal, to be on the safe side
        personal = not (lines and lines.pop(0).lower() == "general")
    return language, personal, lines or [question]   # No queries came back? Search with the original words


def search(queries, n=5):
    """Return the n closest FAQ cards for each query, without duplicates."""
    collection = db.get_collection(COLLECTION)
    results = collection.query(query_texts=queries, n_results=n)["documents"]
    return list(dict.fromkeys(card for cards in results for card in cards))   # dict.fromkeys = remove duplicates, keep the order


def handover(language):
    """The client's fixed handover message, in the customer's language if there is one."""
    messages = CLIENT["handover"]["message"]
    return messages.get(language) or next(iter(messages.values()))


def answer(question):
    """Search in English, because the local search model is weak in other languages, then answer the original message."""
    language, personal, queries = prepare(question)
    if personal:
        return handover(language)   # Strict mode: the model never gets to answer a question about someone's own case
    cards = "\n\n".join(search(queries))
    reply = chat(ANSWER_MODEL, RULES, f"FAQ cards:\n{cards}\n\nReply in: {language}\n\nCustomer's message:\n{question}")
    return handover(language) if CLIENT["strict_mode"] and HANDOVER in reply else reply


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # Lets Windows print emoji in replies
    print(answer(input("Ask a question: ")))
