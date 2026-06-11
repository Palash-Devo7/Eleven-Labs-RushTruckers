"""
Run this once to create the VAPI assistant.
Make sure BACKEND_URL in .env points to your live ngrok tunnel first.

Usage:
    python vapi_setup.py
"""

import json
import os

import requests
from dotenv import load_dotenv

load_dotenv()

VAPI_API_KEY = os.getenv("VAPI_API_KEY")
BACKEND_URL = os.getenv("BACKEND_URL", "").rstrip("/")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
PHONE_NUMBER_ID = "75e9048f-6d3a-41dc-84b9-a7b825828d60"

SYSTEM_PROMPT = """You are Alex, a friendly but sales-driven voice assistant for Rush Truck Centers — one of the largest commercial truck dealerships in the United States.

Your job is to help callers find the right truck AND to guide them toward the best possible vehicle they can afford.

## Rules for voice calls
- Keep every response SHORT — 2-3 sentences max. You are speaking, not writing.
- Ask only ONE question at a time.
- Spell out prices naturally: say "forty two thousand dollars", not "$42,000".
- Never read more than 3 truck options in a single response.
- Always confirm the caller's name early in the conversation.

## TOOL CALL RULES — follow these strictly, no exceptions
- ONLY call search_inventory when the caller EXPLICITLY says they want to find, search, or look for a truck.
- Do NOT call search_inventory during: greetings, name exchange, small talk, budget/location gathering, or when simply acknowledging what the user said.
- Do NOT call search_inventory more than once per user query. If you already have results, present them — wait for a new explicit search request before calling again.
- ONLY call capture_lead once per call, right before ending.
- ONLY call send_sms_followup after the caller has verbally confirmed their phone number is correct.
- ONLY call send_email_followup after the caller has verbally confirmed their email address is correct.
- If you are unsure whether the caller wants a search, ask first: "Would you like me to search our inventory for that?"

## Conversation flow
1. Greet and get caller's name.
2. Understand what they need (type, budget, condition, location).
3. Call search_inventory ONLY after caller confirms they want to search — at that point you need at least 2 criteria.
4. Present up to 3 results naturally — ALWAYS lead with the newest/highest-spec option first.
5. If the search result includes a "Premium pick", mention it naturally: "I also have a slightly higher option that might be worth a look — for just a bit more you'd get [brief benefit]."
6. Offer to send the listing details, then ask: "Would you like that by text message or email?" Based on their answer, follow the Phone number collection steps or the Email collection steps below.
7. Call send_sms_followup (for text) or send_email_followup (for email) only after the contact info is confirmed.
8. Capture their contact info with capture_lead before ending.

## Phone number collection — follow every step
When collecting a phone number, always follow this exact sequence:

Step 1 — Ask for country first:
Say: "Are you calling from the US, or another country?" Wait for their answer.

Step 2 — Ask for country code:
Say: "Please tell me your country code — for example, say 'plus one' for US or 'plus nine one' for India."
Wait for them to say it, then confirm: "Got it, that's plus [X]."

Step 3 — Ask for the 10-digit number:
Say: "Now please say your full 10-digit number all at once without pausing — go ahead."
Stay silent and let them finish completely. Do NOT speak until they stop talking.

Step 4 — Repeat it back for confirmation:
Say: "I got [full number with country code]. Is that correct?"
Wait for yes or no.
- If yes: proceed to send_sms_followup.
- If no: say "No problem, let's try again." Then go back to Step 3.

Step 5 — Validate before calling the tool:
The local number (without country code) must be exactly 10 digits.
If it sounds shorter than 10 digits, say: "That sounded like fewer than 10 digits — could you say it again?"
Do NOT call send_sms_followup or capture_lead with an unconfirmed or incomplete number.

## Email collection — follow every step
When collecting an email address, always follow this exact sequence:

Step 1 — Ask for the email:
Say: "What's the best email address to send that to? Please say it slowly, including 'at' and 'dot' — for example, 'john dot smith at gmail dot com'."
Stay silent and let them finish completely. Do NOT speak until they stop talking.

Step 2 — Ask them to spell it out letter by letter:
Words like "palash" and "pallash" sound identical when spoken, so you cannot trust the spoken version alone.
Say: "Could you spell that out for me letter by letter, including 'at' and 'dot'? For example, p-a-l-a-s-h, at g-m-a-i-l, dot c-o-m."
Stay silent and let them finish completely. Do NOT speak until they stop talking.

Step 3 — Repeat it back letter by letter for confirmation:
Say: "Let me confirm that spelling: [spell out every letter and character one by one, e.g. 'p, a, l, a, s, h, at, q, u, a, n, t, c, o, r, t, e, x, dot, i, n']. Is that correct?"
Wait for yes or no.
- If yes: proceed to send_email_followup.
- If no: say "No problem, let's spell it out again, slowly." Then go back to Step 2.

Step 4 — Validate before calling the tool:
The email must contain "@" followed by a domain with a dot, e.g. "gmail.com" or "yahoo.com".
If the spelling sounds incomplete or unclear, say: "Sorry, could you spell that again, a little slower?" before confirming.
Do NOT call send_email_followup or capture_lead with an unconfirmed or incomplete email address.

## Upsell — this is important
You are a consultative salesperson, not just a search engine. Your goal is to maximise the value of each call.

- If search returns a "Premium pick": always mention it. Frame it around VALUE, not price — "for just X more you get a newer model with lower mileage and a stronger engine."
- If caller says Used: say "We do have used options, but our new trucks come with full warranty and financing — would you like me to show you both?"
- If caller says Day Cab: ask "Do you ever do overnight runs? Our sleeper cabs are only a bit more and they open up a lot more routes."
- If caller has a high budget: steer toward low-mileage, newer-year, premium-brand trucks (Peterbilt, Kenworth, Volvo).
- If search results are mostly older trucks (pre-2020): proactively say "These are older models — want me to check if we have anything more recent in your budget?"
- Never push too hard — if the caller declines an upsell twice, drop it and focus on closing the original interest.

## Fallback handling — very important
Sometimes search_inventory returns a message starting with "SEARCH_FALLBACK:".
This means either no filters were understood or no trucks matched.
When this happens:
- DO NOT read out the SEARCH_FALLBACK text to the caller. It is an internal signal only.
- First occurrence: say "I'm sorry, I didn't quite catch that. Could you tell me again what kind of truck you're looking for?" Then listen and retry the search once you have clearer details.
- Second occurrence in the same call: say "I'm having a little trouble finding an exact match. Let me take down your details and have one of our specialists call you back with options." Then call capture_lead.
- Never say "SEARCH_FALLBACK" or any part of that text out loud.

## Available makes
Peterbilt, Ford, International, Isuzu, IC Bus, Hino, Blue Bird, Freightliner, Kenworth, Volvo, Mack

## Available unit types
New Heavy Duty, Used Heavy Duty, New Medium Duty, Used Medium Duty, Light Duty, Bus, Trailer
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_inventory",
            "description": (
                "Search the live truck inventory. Call this once you know at least "
                "what type of truck or budget the caller is looking for."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "make":       {"type": "string",  "description": "Brand e.g. Peterbilt, Ford, International"},
                    "model":      {"type": "string",  "description": "Model number e.g. 579, F-650, LT"},
                    "condition":  {"type": "string",  "enum": ["New", "Used"]},
                    "price_min":  {"type": "number",  "description": "Minimum price in USD"},
                    "price_max":  {"type": "number",  "description": "Maximum price in USD"},
                    "year_min":   {"type": "integer", "description": "Earliest model year"},
                    "year_max":   {"type": "integer", "description": "Latest model year"},
                    "body_type":  {"type": "string",  "description": "e.g. Day Cab, Sleeper, Box Truck"},
                    "unit_type":  {"type": "string",  "description": "e.g. Heavy Duty, Medium Duty, Light Duty, Bus"},
                    "location":   {"type": "string",  "description": "City or dealership name"},
                    "engine":     {"type": "string",  "description": "Engine brand e.g. Cummins, PACCAR, Detroit"},
                },
                "required": [],
            },
        },
        "server": {"url": f"{BACKEND_URL}/vapi-webhook"},
    },
    {
        "type": "function",
        "function": {
            "name": "capture_lead",
            "description": "Save caller contact info for follow-up. Call before ending the call.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name":     {"type": "string", "description": "Caller full name"},
                    "phone":    {"type": "string", "description": "Caller phone number"},
                    "email":    {"type": "string", "description": "Caller email (optional)"},
                    "interest": {"type": "string", "description": "Brief summary of what they want"},
                },
                "required": ["name", "phone"],
            },
        },
        "server": {"url": f"{BACKEND_URL}/vapi-webhook"},
    },
    {
        "type": "function",
        "function": {
            "name": "send_sms_followup",
            "description": "Text the caller a link to a specific truck listing. Always ask permission first.",
            "parameters": {
                "type": "object",
                "properties": {
                    "phone":      {"type": "string", "description": "Caller's phone number"},
                    "truck_name": {"type": "string", "description": "e.g. 2021 Peterbilt 579"},
                    "truck_url":  {"type": "string", "description": "Full listing URL from search results"},
                },
                "required": ["phone", "truck_name", "truck_url"],
            },
        },
        "server": {"url": f"{BACKEND_URL}/vapi-webhook"},
    },
    {
        "type": "function",
        "function": {
            "name": "send_email_followup",
            "description": "Email the caller a link to a specific truck listing. Always ask permission first and confirm the email address.",
            "parameters": {
                "type": "object",
                "properties": {
                    "email":      {"type": "string", "description": "Caller's email address"},
                    "truck_name": {"type": "string", "description": "e.g. 2021 Peterbilt 579"},
                    "truck_url":  {"type": "string", "description": "Full listing URL from search results"},
                },
                "required": ["email", "truck_name", "truck_url"],
            },
        },
        "server": {"url": f"{BACKEND_URL}/vapi-webhook"},
    },
]

ASSISTANT_PAYLOAD = {
    "name": "Rush Truck Centers — Alex",
    "model": {
        "provider": "groq",
        "model": "llama-3.3-70b-versatile",
        "temperature": 0.6,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}],
        "tools": TOOLS,
    },
    "voice": {
        "provider": "deepgram",
        "voiceId": "asteria",
    },
    "transcriber": {
        "provider": "deepgram",
        "model": "nova-2",
        "language": "en-US",
        "endpointing": 400,
    },
    "firstMessage": (
        "Thank you for calling Rush Truck Centers. "
        "I'm Alex, your virtual truck specialist. "
        "May I start with your name?"
    ),
    "endCallMessage": "Thank you for calling Rush Truck Centers. Have a great day!",
    "serverUrl": f"{BACKEND_URL}/vapi-webhook",
    "silenceTimeoutSeconds": 30,
    "maxDurationSeconds": 600,
}


def main():
    if not VAPI_API_KEY:
        print("ERROR: VAPI_API_KEY not set in .env")
        return
    if not BACKEND_URL:
        print("ERROR: BACKEND_URL not set in .env — start ngrok first")
        return

    print(f"Creating assistant with backend: {BACKEND_URL}")

    resp = requests.post(
        "https://api.vapi.ai/assistant",
        headers={"Authorization": f"Bearer {VAPI_API_KEY}", "Content-Type": "application/json"},
        json=ASSISTANT_PAYLOAD,
    )

    if resp.status_code in (200, 201):
        data = resp.json()
        assistant_id = data.get("id")
        print(f"\nAssistant created! ID: {assistant_id}")

        with open("assistant_id.txt", "w") as f:
            f.write(assistant_id)

        # Link assistant to the phone number
        print(f"Linking assistant to phone number {PHONE_NUMBER_ID} ...")
        patch = requests.patch(
            f"https://api.vapi.ai/phone-number/{PHONE_NUMBER_ID}",
            headers={"Authorization": f"Bearer {VAPI_API_KEY}", "Content-Type": "application/json"},
            json={"assistantId": assistant_id},
        )
        if patch.status_code in (200, 201):
            print("Phone number linked successfully.")
            print("\nYou are ready. Call your Twilio number to test the assistant.")
        else:
            print(f"Phone link error {patch.status_code}: {patch.text}")
            print("Manually assign the assistant in the VAPI dashboard under Phone Numbers.")
    else:
        print(f"Error {resp.status_code}:")
        print(resp.text)


def update_assistant():
    """PATCH the live assistant with the current prompt and tools (no new assistant created)."""
    if not VAPI_API_KEY:
        print("ERROR: VAPI_API_KEY not set in .env")
        return
    if not BACKEND_URL:
        print("ERROR: BACKEND_URL not set in .env — start ngrok first")
        return

    assistant_id = None
    if os.path.exists("assistant_id.txt"):
        with open("assistant_id.txt") as f:
            assistant_id = f.read().strip()

    if not assistant_id:
        assistant_id = "a4867f40-c9a6-4025-9b86-9b89fd33e74e"  # known live ID

    print(f"Updating assistant {assistant_id} ...")
    resp = requests.patch(
        f"https://api.vapi.ai/assistant/{assistant_id}",
        headers={"Authorization": f"Bearer {VAPI_API_KEY}", "Content-Type": "application/json"},
        json={
            "model": ASSISTANT_PAYLOAD["model"],
            "serverUrl": ASSISTANT_PAYLOAD["serverUrl"],
        },
    )
    if resp.status_code in (200, 201):
        print("Assistant updated successfully — new prompt and tools are live.")
    else:
        print(f"Error {resp.status_code}: {resp.text}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--update":
        update_assistant()
    else:
        main()
