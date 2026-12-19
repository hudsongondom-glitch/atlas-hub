import hashlib

import chromadb

from client import CLIENT, ROOT

FAQ_FILE = CLIENT["folder"] / "faq.md"
DB_DIR = ROOT / "db"
COLLECTION = f"faq_{CLIENT['slug']}"   # Each client has its own index, so two FAQs never mix


def read_faq(path):
    """Cut the FAQ at each '## ' heading, so every question stays with its answer."""
    sections = path.read_text(encoding="utf-8").split("\n## ")[1:]   # [1:] skips the title and notice before the first question
    chunks = []
    for section in sections:
        question, _, text = section.partition("\n")                  # First line = the question, the rest = the answer
        chunks.append({"question": question.strip(), "text": f"{question.strip()}\n{text.strip()}"})
    if not chunks:
        raise SystemExit(f"No questions found in {path}. Start each question on its own line with '## '.")
    return chunks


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
