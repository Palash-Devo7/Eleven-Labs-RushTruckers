import sqlite3
import json
import os
from pathlib import Path

DB_PATH = "inventory.db"
JSON_PATH = "rush-truck-centers-inventory.json"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    if Path(DB_PATH).exists():
        print(f"[DB] Database ready ({Path(DB_PATH).stat().st_size // 1024} KB)")
        return

    print("[DB] Loading inventory into SQLite...")
    with open(JSON_PATH, encoding="utf-8") as f:
        records = json.load(f)

    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            uid          TEXT PRIMARY KEY,
            stock_number TEXT,
            vin          TEXT,
            name         TEXT,
            condition    TEXT,
            make         TEXT,
            model        TEXT,
            year         INTEGER,
            price        REAL,
            price_display TEXT,
            engine       TEXT,
            transmission TEXT,
            fuel_type    TEXT,
            mileage      TEXT,
            color        TEXT,
            body_type    TEXT,
            unit_type    TEXT,
            gvwr         TEXT,
            wheelbase    TEXT,
            location     TEXT,
            phone        TEXT,
            url          TEXT,
            image        TEXT
        )
    """)

    for col in ("make", "model", "condition", "price", "year", "unit_type", "body_type", "location"):
        c.execute(f"CREATE INDEX IF NOT EXISTS idx_{col} ON inventory({col})")

    rows = [
        (
            r.get("uid"), r.get("stock_number"), r.get("vin"), r.get("name"),
            r.get("condition"), r.get("make"), r.get("model"), r.get("year"),
            r.get("price"), r.get("price_display"), r.get("engine"),
            r.get("transmission"), r.get("fuel_type"), r.get("mileage"),
            r.get("color"), r.get("body_type"), r.get("unit_type"),
            r.get("gvwr"), r.get("wheelbase"), r.get("location"),
            r.get("phone"), r.get("url"), r.get("image"),
        )
        for r in records
    ]

    c.executemany("INSERT OR REPLACE INTO inventory VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()
    print(f"[DB] Loaded {len(records)} records.")
