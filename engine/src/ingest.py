import hashlib

import chromadb

from client import CLIENT, ROOT
from packs import faq_problems, read_faq

FAQ_FILE = CLIENT["folder"] / "faq.md"
DB_DIR = ROOT / "db"
COLLECTION = f"faq_{CLIENT['slug']}"   # Each client has its own index, so two FAQs never mix


def store_chunks(db, chunks, fingerprint):
    """Rebuild this client's index from scratch, so deleted or edited questions don't linger."""
    if COLLECTION in [c.name for c in db.list_collections()]:
        db.delete_collection(COLLECTION)
    collection = db.create_collection(COLLECTION, metadata={"fingerprint": fingerprint})
    collection.add(
        ids=[f"faq-{i}" for i in range(len(chunks))],
        documents=[c["text"] for c in chunks],
        metadatas=[{"question": c["question"]} for c in chunks],
    )
    return collection


def ensure_index(db):
    """Rebuild the index only if the FAQ changed since last time. Returns True if it was rebuilt."""
    chunks = read_faq(FAQ_FILE)
    if faq_problems(chunks):
        raise SystemExit("The FAQ has mistakes:\n  - " + "\n  - ".join(faq_problems(chunks)))
    fingerprint = hashlib.sha256("\n".join(c["text"] for c in chunks).encode()).hexdigest()   # Any change to the text gives a different fingerprint
    if COLLECTION in [c.name for c in db.list_collections()]:
        collection = db.get_collection(COLLECTION)
        if (collection.metadata or {}).get("fingerprint") == fingerprint and collection.count() == len(chunks):
            return False
    store_chunks(db, chunks, fingerprint)
    return True


if __name__ == "__main__":
    rebuilt = ensure_index(chromadb.PersistentClient(path=DB_DIR))
    print(f"{CLIENT['name']}: {'search index rebuilt' if rebuilt else 'search index is already up to date'}")
