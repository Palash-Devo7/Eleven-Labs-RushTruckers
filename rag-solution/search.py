from database import get_collection

TOP_K = 5

# Internal signals — never read aloud by the assistant
FALLBACK_NO_PARAMS = (
    "SEARCH_FALLBACK: No query received. "
    "Ask the caller: what type of truck are you looking for, and what's your approximate budget?"
)

FALLBACK_NO_RESULTS = (
    "SEARCH_FALLBACK: No trucks matched that description. "
    "Ask the caller to either repeat what they need in different words, "
    "or relax one constraint (budget, location, or condition)."
)


def search_inventory(params: dict) -> str:
    query = params.get("query", "").strip()

    if not query:
        return FALLBACK_NO_PARAMS

    collection = get_collection()

    results = collection.query(
        query_texts=[query],
        n_results=TOP_K,
        include=["metadatas", "distances"],
    )

    metadatas = results["metadatas"][0]
    distances = results["distances"][0]
    print(f"DEBUG: Retrieved {len(metadatas)} results with distances {distances}, and metadata value  = {metadatas[0]} ")

    if not metadatas:
        return FALLBACK_NO_RESULTS

    # Keep only results with reasonable similarity (cosine distance < 0.85)
    matched = [
        (meta, dist)
        for meta, dist in zip(metadatas, distances)
        if dist < 0.85
    ]

    if not matched:
        return FALLBACK_NO_RESULTS

    response = f"Here are the top {len(matched)} trucks that best match what you're looking for:\n\n"

    for i, (meta, dist) in enumerate(matched, 1):
        mileage_part = ""
        if meta.get("mileage") and int(meta["mileage"]) > 0:
            mileage_part = f", {int(meta['mileage']):,} miles"

        response += (
            f"{i}. {meta.get('name', 'Truck')} — {meta.get('price_display', 'call for price')}, "
            f"{meta.get('condition', '')}, {meta.get('engine', '')}, "
            f"{meta.get('transmission', '')}{mileage_part}. "
            f"At {meta.get('location', '')}. "
            f"Stock #{meta.get('stock_number', '')}. "
            f"Listing: {meta.get('url', '')}\n"
        )

    response += _build_upsell(query, matched, collection)
    return response


def _build_upsell(query: str, matched: list, collection) -> str:
    upsell = ""

    # 1. Budget-stretch premium pick
    #    Find the highest price among matched results, then query for 1 truck above it
    #    using the same semantic intent + "premium" boost.
    prices = [m[0].get("price", 0) for m in matched if m[0].get("price", 0) > 0]
    if prices:
        max_matched_price = max(prices)
        stretch_ceiling = max_matched_price * 1.25

        try:
            premium_results = collection.query(
                query_texts=[query + " premium low mileage newer year high spec"],
                n_results=1,
                where={"$and": [
                    {"price": {"$gt": max_matched_price}},
                    {"price": {"$lte": stretch_ceiling}},
                ]},
                include=["metadatas", "distances"],
            )
            premium_metas = premium_results["metadatas"][0]
            premium_dists = premium_results["distances"][0]

            if premium_metas and premium_dists[0] < 0.90:
                p = premium_metas[0]
                diff = int(p.get("price", 0) - max_matched_price)
                mileage_part = (
                    f", {int(p['mileage']):,} miles"
                    if p.get("mileage") and int(p["mileage"]) > 0
                    else ""
                )
                upsell += (
                    f"\nPremium pick — for just {diff:,} dollars more: "
                    f"{p.get('name', 'Truck')} at {p.get('price_display', '')}{mileage_part}, "
                    f"{p.get('condition', '')}, {p.get('engine', '')}. "
                    f"Stock #{p.get('stock_number', '')}. "
                    f"Would you like to hear more about this one?"
                )
        except Exception:
            pass  # metadata filter unsupported on older ChromaDB builds — skip silently

    # 2. Condition upgrade — used results → offer new
    conditions = {m[0].get("condition", "").lower() for m in matched}
    if "used" in conditions:
        upsell += (
            "\n\nThese are used options. We also carry new trucks — "
            "would you like me to search new inventory for a similar spec?"
        )

    # 3. Body-type upgrade — day cab → sleeper
    body_types = {m[0].get("body_type", "").lower() for m in matched}
    if any("day" in b for b in body_types):
        upsell += (
            "\n\nIf you ever do overnight runs, I can also check sleeper cab options — "
            "they're a popular upgrade for long-haul drivers."
        )

    # 4. Year nudge — if results are mostly older trucks
    years = [m[0].get("year", 0) for m in matched if m[0].get("year", 0) > 0]
    if years and max(years) < 2020:
        upsell += (
            "\n\nI notice these are older models. Want me to search for newer trucks "
            "in a similar price range?"
        )

    return upsell
