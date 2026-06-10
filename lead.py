from datetime import datetime

from database import insert_lead


def save_lead(params: dict) -> str:
    lead = {
        "name": params.get("name", "Unknown"),
        "phone": params.get("phone", ""),
        "email": params.get("email", ""),
        "interest": params.get("interest", ""),
        "timestamp": datetime.now().isoformat(),
    }

    insert_lead(lead)

    name = lead["name"]
    return (
        f"Perfect, I've noted your details, {name}. "
        "A Rush Truck Centers specialist will follow up with you shortly."
    )
