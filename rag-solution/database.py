import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from pathlib import Path

CHROMA_PATH = Path(__file__).parent / "chroma_db"
COLLECTION_NAME = "truck_inventory"

_client = None
_collection = None


def get_collection():
    global _client, _collection
    if _collection is not None:
        return _collection

    if not CHROMA_PATH.exists():
        raise RuntimeError(
            "ChromaDB not found. Run `python ingest.py` first to build the vector index."
        )

    ef = SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
    _client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    _collection = _client.get_collection(name=COLLECTION_NAME, embedding_function=ef)
    count = _collection.count()
    print(f"[DB] ChromaDB ready — {count:,} truck vectors loaded.")
    return _collection
