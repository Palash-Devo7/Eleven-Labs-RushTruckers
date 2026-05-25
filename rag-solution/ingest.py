"""
One-time ingestion script. Run before starting the server.

    python ingest.py

Reads rush-truck-centers-inventory.json from the parent folder,
converts each record to a natural language description, embeds it
with all-MiniLM-L6-v2, and stores everything in ChromaDB.

Re-running will skip records already in the collection (idempotent).
"""

import json
import sys
import time
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

JSON_PATH = Path(__file__).parent.parent / "rush-truck-centers-inventory.json"
CHROMA_PATH = Path(__file__).parent / "chroma_db"
COLLECTION_NAME = "truck_inventory"
BATCH_SIZE = 500


def record_to_text(r: dict) -> str:
    parts = []

    year_make_model = " ".join(filter(None, [
        str(r.get("year", "")),
        r.get("make", ""),
        r.get("model", ""),
    ]))
    if year_make_model.strip():
        parts.append(year_make_model.strip())

    if r.get("body_type"):
        parts.append(r["body_type"])
    if r.get("unit_type"):
        parts.append(r["unit_type"])
    if r.get("condition"):
        parts.append(f"Condition: {r['condition']}")
    if r.get("price_display"):
        parts.append(f"Price: {r['price_display']}")

    mileage = r.get("mileage")
    if mileage and str(mileage).isdigit():
        parts.append(f"Mileage: {int(mileage):,} miles")

    if r.get("engine"):
        parts.append(f"Engine: {r['engine']}")
    if r.get("transmission"):
        parts.append(f"Transmission: {r['transmission']}")
    if r.get("fuel_type"):
        parts.append(f"Fuel: {r['fuel_type']}")
    if r.get("location"):
        parts.append(f"Location: {r['location']}")
    if r.get("stock_number"):
        parts.append(f"Stock: {r['stock_number']}")

    return " | ".join(parts)


def safe_meta(r: dict) -> dict:
    """ChromaDB metadata values must be str/int/float/bool — no None."""
    def _v(val, default):
        return val if val is not None else default

    mileage = r.get("mileage")
    mileage_int = int(mileage) if mileage and str(mileage).isdigit() else 0

    return {
        "uid":           _v(r.get("uid"), ""),
        "stock_number":  _v(r.get("stock_number"), ""),
        "name":          _v(r.get("name"), ""),
        "make":          _v(r.get("make"), ""),
        "model":         _v(r.get("model"), ""),
        "year":          int(r["year"]) if r.get("year") else 0,
        "condition":     _v(r.get("condition"), ""),
        "price":         float(r["price"]) if r.get("price") else 0.0,
        "price_display": _v(r.get("price_display"), ""),
        "mileage":       mileage_int,
        "engine":        _v(r.get("engine"), ""),
        "transmission":  _v(r.get("transmission"), ""),
        "fuel_type":     _v(r.get("fuel_type"), ""),
        "body_type":     _v(r.get("body_type"), ""),
        "unit_type":     _v(r.get("unit_type"), ""),
        "location":      _v(r.get("location"), ""),
        "url":           _v(r.get("url"), ""),
        "color":         _v(r.get("color"), ""),
    }


def main():
    if not JSON_PATH.exists():
        print(f"ERROR: {JSON_PATH} not found.")
        sys.exit(1)

    print(f"Loading {JSON_PATH.name} ...")
    with open(JSON_PATH, encoding="utf-8") as f:
        records = json.load(f)
    print(f"  {len(records):,} records loaded.")

    print("Initialising ChromaDB ...")
    ef = SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
    client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )

    existing = set(collection.get(include=[])["ids"])
    print(f"  {len(existing):,} records already in collection.")

    to_add = [r for r in records if r.get("uid") and r["uid"] not in existing]
    if not to_add:
        print("Nothing new to ingest. Collection is up to date.")
        return

    print(f"Embedding and inserting {len(to_add):,} records in batches of {BATCH_SIZE} ...")
    t0 = time.time()

    for i in range(0, len(to_add), BATCH_SIZE):
        batch = to_add[i : i + BATCH_SIZE]
        collection.add(
            ids=[r["uid"] for r in batch],
            documents=[record_to_text(r) for r in batch],
            metadatas=[safe_meta(r) for r in batch],
        )
        done = min(i + BATCH_SIZE, len(to_add))
        elapsed = time.time() - t0
        print(f"  {done:,}/{len(to_add):,}  ({elapsed:.1f}s)")

    total = time.time() - t0
    print(f"\nDone. {len(to_add):,} records ingested in {total:.1f}s.")
    print(f"ChromaDB stored at: {CHROMA_PATH}")


if __name__ == "__main__":
    main()
