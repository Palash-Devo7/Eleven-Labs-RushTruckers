import difflib
from database import get_conn

# ── Fuzzy normalization ────────────────────────────────────────────────────────

KNOWN_MAKES = [
    "Peterbilt", "Ford", "International", "Isuzu", "IC Bus",
    "Hino", "Blue Bird", "Freightliner", "Kenworth", "Volvo", "Mack",
]

# Common voice/typo variants → canonical make name
_MAKE_ALIASES = {
    "pete": "Peterbilt",
    "petes": "Peterbilt",
    "peterbuilt": "Peterbilt",
    "peterbult": "Peterbilt",
    "peterbil": "Peterbilt",
    "freightlinar": "Freightliner",
    "frieghtliner": "Freightliner",
    "freightliner": "Freightliner",
    "kenworthy": "Kenworth",
    "kenworth trucks": "Kenworth",
    "intl": "International",
    "international truck": "International",
    "icbus": "IC Bus",
    "ic": "IC Bus",
    "bluebird": "Blue Bird",
}

# Common voice/typo variants → canonical body type (as stored in DB)
_BODY_ALIASES = {
    "sleeper cab": "sleeper",
    "sleeper truck": "sleeper",
    "semi": "sleeper",
    "18 wheeler": "sleeper",
    "eighteen wheeler": "sleeper",
    "daycab": "day cab",
    "day": "day cab",
    "box truck": "box",
    "box van": "box",
    "flatbed truck": "flatbed",
    "flat bed": "flatbed",
    "dump truck": "dump",
    "tanker truck": "tanker",
}


def _normalize_make(value: str) -> str:
    if not value:
        return value
    lower = value.lower().strip()
    if lower in _MAKE_ALIASES:
        return _MAKE_ALIASES[lower]
    candidates = [m.lower() for m in KNOWN_MAKES]
    matches = difflib.get_close_matches(lower, candidates, n=1, cutoff=0.72)
    if matches:
        return KNOWN_MAKES[candidates.index(matches[0])]
    return value


def _normalize_body(value: str) -> str:
    if not value:
        return value
    lower = value.lower().strip()
    return _BODY_ALIASES.get(lower, value)


# Fields that count as a meaningful search signal
_SEARCH_FIELDS = (
    "make", "model", "condition", "price_max", "price_min",
    "year_min", "year_max", "body_type", "unit_type", "location", "engine",
)

# Fallback signal — returned to VAPI so the prompt knows to ask for clarification
FALLBACK_NO_PARAMS = (
    "SEARCH_FALLBACK: I didn't catch enough details to search. "
    "Ask the caller: what type of truck are you looking for, and what's your approximate budget?"
)

FALLBACK_NO_RESULTS = (
    "SEARCH_FALLBACK: No trucks matched those filters. "
    "Ask the caller to either relax one constraint (budget, location, or condition) "
    "or repeat what they're looking for in different words."
)


# ── Main search ────────────────────────────────────────────────────────────────

def search_inventory(params: dict) -> str:
    # Normalise fuzzy inputs before building SQL
    params = dict(params)
    if params.get("make"):
        params["make"] = _normalize_make(params["make"])
    if params.get("body_type"):
        params["body_type"] = _normalize_body(params["body_type"])

    # Guard: if no usable filter was extracted at all, ask caller to repeat
    if not any(params.get(f) is not None and params.get(f) != "" for f in _SEARCH_FIELDS):
        return FALLBACK_NO_PARAMS

    conn = get_conn()
    c = conn.cursor()

    conditions, values = [], []

    if params.get("make"):
        conditions.append("LOWER(make) LIKE ?")
        values.append(f"%{params['make'].lower()}%")

    if params.get("model"):
        conditions.append("LOWER(model) LIKE ?")
        values.append(f"%{params['model'].lower()}%")

    if params.get("condition"):
        conditions.append("LOWER(condition) = ?")
        values.append(params["condition"].lower())

    if params.get("price_max") is not None:
        conditions.append("price <= ?")
        values.append(float(params["price_max"]))

    if params.get("price_min") is not None:
        conditions.append("price >= ?")
        values.append(float(params["price_min"]))

    if params.get("year_min") is not None:
        conditions.append("year >= ?")
        values.append(int(params["year_min"]))

    if params.get("year_max") is not None:
        conditions.append("year <= ?")
        values.append(int(params["year_max"]))

    if params.get("body_type"):
        conditions.append("LOWER(body_type) LIKE ?")
        values.append(f"%{params['body_type'].lower()}%")

    if params.get("unit_type"):
        conditions.append("LOWER(unit_type) LIKE ?")
        values.append(f"%{params['unit_type'].lower()}%")

    if params.get("location"):
        conditions.append("LOWER(location) LIKE ?")
        values.append(f"%{params['location'].lower()}%")

    if params.get("engine"):
        conditions.append("LOWER(engine) LIKE ?")
        values.append(f"%{params['engine'].lower()}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    total = c.execute(f"SELECT COUNT(*) FROM inventory {where}", values).fetchone()[0]
    rows = c.execute(
        f"SELECT * FROM inventory {where} ORDER BY year DESC, price ASC LIMIT 5",
        values,
    ).fetchall()

    if not rows:
        conn.close()
        return FALLBACK_NO_RESULTS

    label = "truck" if total == 1 else "trucks"
    response = f"I found {total} {label} matching your criteria. Here are the top {len(rows)}:\n\n"

    for i, row in enumerate(rows, 1):
        mileage_part = f", {int(row['mileage']):,} miles" if row["mileage"] and str(row["mileage"]).isdigit() else ""
        response += (
            f"{i}. {row['name']} — {row['price_display']}, "
            f"{row['condition']}, {row['engine']}, "
            f"{row['transmission']}{mileage_part}. "
            f"At {row['location']}. Stock #{row['stock_number']}. "
            f"Listing: {row['url']}\n"
        )

    # ── Upsell block ──────────────────────────────────────────────────────────
    response += _build_upsell(params, c, rows)

    conn.close()
    return response


def _build_upsell(params: dict, cursor, main_rows) -> str:
    upsell = ""

    # 1. Budget-stretch premium pick
    #    Show 1 truck priced up to 25% above their ceiling — higher spec, newer year.
    price_max = params.get("price_max")
    if price_max is not None:
        stretch = float(price_max) * 1.25
        extra_conditions = ["price > ?", "price <= ?"]
        extra_values = [float(price_max), stretch]

        # Keep same make/body_type/location constraints for relevance
        if params.get("make"):
            extra_conditions.append("LOWER(make) LIKE ?")
            extra_values.append(f"%{params['make'].lower()}%")
        if params.get("body_type"):
            extra_conditions.append("LOWER(body_type) LIKE ?")
            extra_values.append(f"%{params['body_type'].lower()}%")
        if params.get("location"):
            extra_conditions.append("LOWER(location) LIKE ?")
            extra_values.append(f"%{params['location'].lower()}%")

        premium = cursor.execute(
            "SELECT * FROM inventory WHERE " + " AND ".join(extra_conditions)
            + " ORDER BY year DESC, mileage ASC LIMIT 1",
            extra_values,
        ).fetchone()

        if premium:
            diff = int(premium["price"] - float(price_max))
            mileage_part = (
                f", {int(premium['mileage']):,} miles"
                if premium["mileage"] and str(premium["mileage"]).isdigit()
                else ""
            )
            upsell += (
                f"\nPremium pick — for just {diff:,} dollars more: "
                f"{premium['name']} at {premium['price_display']}{mileage_part}, "
                f"{premium['condition']}, {premium['engine']}. "
                f"Stock #{premium['stock_number']}. "
                f"Would you like to hear more about this one?"
            )

    # 2. Condition upgrade — used → suggest new
    cond = params.get("condition", "").lower()
    if cond == "used":
        upsell += (
            "\n\nThese are our used options. We also have new trucks available — "
            "would you like me to check new inventory for a similar spec?"
        )

    # 3. Body-type upgrade — day cab → sleeper
    body = params.get("body_type", "").lower()
    if "day" in body:
        upsell += (
            "\n\nIf you ever do long-haul routes, I can also pull up sleeper cab options — "
            "they're popular upgrades for drivers who spend nights on the road."
        )

    # 4. Year upgrade — if results are older trucks, nudge toward newer
    years = [row["year"] for row in main_rows if row["year"]]
    if years and max(years) < 2020:
        upsell += (
            "\n\nI notice these are older models. Would you like me to also check "
            "more recent years — we have newer trucks that may better fit your needs."
        )

    return upsell
