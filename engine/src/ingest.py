import hashlib

import chromadb

from client import ROOT
from packs import faq_problems, read_faq

DB_DIR = ROOT / "db"


def collection_name(client):
    """Each client has its own index, so two FAQs never mix."""
    return f"faq_{client['slug']}"


def store_chunks(db, name, chunks, fingerprint):
    """Rebuild one client's index from scratch, so deleted or edited questions don't linger."""
    if name in [c.name for c in db.list_collections()]:
        db.delete_collection(name)
    collection = db.create_collection(name, metadata={"fingerprint": fingerprint})
    collection.add(
        ids=[f"faq-{i}" for i in range(len(chunks))],
        documents=[c["text"] for c in chunks],
        metadatas=[{"question": c["question"]} for c in chunks],
    )
    return collection


def ensure_index(db, client):
    """Rebuild the client's index only if its FAQ changed since last time. Returns True if it was rebuilt."""
    chunks = read_faq(client["folder"] / "faq.md")
    if faq_problems(chunks):
        raise SystemExit("The FAQ has mistakes:\n  - " + "\n  - ".join(faq_problems(chunks)))
    fingerprint = hashlib.sha256("\n".join(c["text"] for c in chunks).encode()).hexdigest()   # Any change to the text gives a different fingerprint
    name = collection_name(client)
    if name in [c.name for c in db.list_collections()]:
        collection = db.get_collection(name)
        if (collection.metadata or {}).get("fingerprint") == fingerprint and collection.count() == len(chunks):
            return False
    store_chunks(db, name, chunks, fingerprint)
    return True


if __name__ == "__main__":
    from client import CLIENT
    rebuilt = ensure_index(chromadb.PersistentClient(path=DB_DIR), CLIENT)
    print(f"{CLIENT['name']}: {'search index rebuilt' if rebuilt else 'search index is already up to date'}")
