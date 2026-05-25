import json
import os
from datetime import datetime

LEADS_FILE = "leads.json"


def save_lead(params: dict) -> str:
    lead = {
        "name": params.get("name", "Unknown"),
        "phone": params.get("phone", ""),
        "email": params.get("email", ""),
        "interest": params.get("interest", ""),
        "timestamp": datetime.now().isoformat(),
    }

    leads = []
    if os.path.exists(LEADS_FILE):
        with open(LEADS_FILE, encoding="utf-8") as f:
            leads = json.load(f)

    leads.append(lead)

    with open(LEADS_FILE, "w", encoding="utf-8") as f:
        json.dump(leads, f, indent=2)

    name = lead["name"]
    return (
        f"Perfect, I've noted your details, {name}. "
        "A Rush Truck Centers specialist will follow up with you shortly."
    )
