import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = "inventory.db"
JSON_PATH = "rush-truck-centers-inventory.json"
LEADS_JSON_PATH = "leads.json"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT,
            phone     TEXT,
            email     TEXT,
            interest  TEXT,
            timestamp TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS interactions (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            tool_name TEXT,
            args      TEXT,
            result    TEXT
        )
    """)
    conn.commit()

    c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='inventory'")
    if c.fetchone() is None:
        _load_inventory(conn)

    _migrate_leads_json(conn)

    conn.close()
    print(f"[DB] Database ready ({Path(DB_PATH).stat().st_size // 1024} KB)")


def _load_inventory(conn: sqlite3.Connection):
    print("[DB] Loading inventory into SQLite...")
    with open(JSON_PATH, encoding="utf-8") as f:
        records = json.load(f)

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
    print(f"[DB] Loaded {len(records)} records.")


def _migrate_leads_json(conn: sqlite3.Connection):
    if not os.path.exists(LEADS_JSON_PATH):
        return

    c = conn.cursor()
    if c.execute("SELECT COUNT(*) FROM leads").fetchone()[0] > 0:
        return

    with open(LEADS_JSON_PATH, encoding="utf-8") as f:
        leads = json.load(f)

    rows = [
        (l.get("name", ""), l.get("phone", ""), l.get("email", ""), l.get("interest", ""), l.get("timestamp", ""))
        for l in leads
    ]
    c.executemany("INSERT INTO leads (name, phone, email, interest, timestamp) VALUES (?,?,?,?,?)", rows)
    conn.commit()
    print(f"[DB] Migrated {len(rows)} leads from {LEADS_JSON_PATH}")


# ── Leads ────────────────────────────────────────────────────────────────────

def insert_lead(lead: dict):
    conn = get_conn()
    conn.execute(
        "INSERT INTO leads (name, phone, email, interest, timestamp) VALUES (?,?,?,?,?)",
        (lead.get("name", ""), lead.get("phone", ""), lead.get("email", ""), lead.get("interest", ""), lead.get("timestamp", "")),
    )
    conn.commit()
    conn.close()


def get_leads(limit: int = 200) -> list[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM leads ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Interactions ─────────────────────────────────────────────────────────────

def log_interaction(tool_name: str, args: dict, result: str):
    conn = get_conn()
    conn.execute(
        "INSERT INTO interactions (timestamp, tool_name, args, result) VALUES (?,?,?,?)",
        (datetime.now().isoformat(), tool_name, json.dumps(args), result),
    )
    conn.commit()
    conn.close()


def get_interactions(limit: int = 200) -> list[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM interactions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Dashboard stats ──────────────────────────────────────────────────────────

def get_dashboard_stats() -> dict:
    conn = get_conn()
    c = conn.cursor()

    total_leads = c.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    total_interactions = c.execute("SELECT COUNT(*) FROM interactions").fetchone()[0]
    total_inventory = c.execute("SELECT COUNT(*) FROM inventory").fetchone()[0]
    avg_price = c.execute("SELECT AVG(price) FROM inventory WHERE price > 0").fetchone()[0]

    interactions_by_tool = [
        dict(r) for r in c.execute(
            "SELECT tool_name, COUNT(*) as count FROM interactions GROUP BY tool_name ORDER BY count DESC"
        ).fetchall()
    ]

    inventory_by_make = [
        dict(r) for r in c.execute(
            "SELECT make, COUNT(*) as count FROM inventory GROUP BY make ORDER BY count DESC"
        ).fetchall()
    ]

    inventory_by_condition = [
        dict(r) for r in c.execute(
            "SELECT condition, COUNT(*) as count FROM inventory GROUP BY condition"
        ).fetchall()
    ]

    inventory_by_unit_type = [
        dict(r) for r in c.execute(
            "SELECT unit_type, COUNT(*) as count FROM inventory GROUP BY unit_type ORDER BY count DESC"
        ).fetchall()
    ]

    conn.close()
    return {
        "total_leads": total_leads,
        "total_interactions": total_interactions,
        "total_inventory": total_inventory,
        "avg_price": avg_price,
        "interactions_by_tool": interactions_by_tool,
        "inventory_by_make": inventory_by_make,
        "inventory_by_condition": inventory_by_condition,
        "inventory_by_unit_type": inventory_by_unit_type,
    }
