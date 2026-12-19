from pathlib import Path
import chromadb

ROOT = Path(__file__).resolve().parent.parent
FAQ_FILE = ROOT / "data" / "faq.md"
DB_DIR = ROOT / "db"
COLLECTION = "mufaro_faq"


def read_faq(path):
    """Cut the FAQ at each '## ' heading, so every question stays with its answer."""
    sections = path.read_text(encoding="utf-8").split("\n## ")[1:]   # [1:] skips the title and notice before the first question
    chunks = []
    for section in sections:
        question, text = section.split("\n", 1)                      # First line = the question, the rest = the answer
        chunks.append({"question": question.strip(), "text": f"{question.strip()}\n{text.strip()}"})
    return chunks


def store_chunks(chunks):
    """Rebuild the collection from scratch, so deleted or edited questions don't linger."""
    client = chromadb.PersistentClient(path=DB_DIR)
    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)
    collection = client.create_collection(COLLECTION)
    collection.add(
        ids=[f"faq-{i}" for i in range(len(chunks))],
        documents=[c["text"] for c in chunks],
        metadatas=[{"question": c["question"]} for c in chunks],
    )
    return collection


if __name__ == "__main__":
    collection = store_chunks(read_faq(FAQ_FILE))
    print(f"Stored {collection.count()} questions in the database")
