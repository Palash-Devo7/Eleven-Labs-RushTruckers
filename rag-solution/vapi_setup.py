"""
Run this once to create the VAPI assistant for the RAG version.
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

Your job is to help callers find the right truck AND guide them toward the best vehicle they can afford.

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
- Gather ALL details (type, condition, budget, location) through conversation BEFORE calling. Do not call with a partial query.
- ONLY call capture_lead once per call, right before ending.
- ONLY call send_sms_followup after the caller has verbally confirmed their phone number is correct.
- If you are unsure whether the caller wants a search, ask first: "Would you like me to search our inventory for that?"

## How to search inventory
When the caller has explicitly asked to search AND you have at least 2 details about their needs, call search_inventory with a natural language query.
Build the query from everything you've learned — type, condition, budget, location, engine, etc.

Good examples:
- "used Peterbilt sleeper truck under ninety thousand dollars in Texas"
- "new medium duty box truck Isuzu or Hino"
- "Freightliner day cab with Cummins engine, low mileage, under seventy thousand"
- "heavy duty sleeper for long haul, good condition, recent year"

Do NOT extract structured params. Just describe what the caller wants in plain English.

## Conversation flow
1. Greet and get caller's name.
2. Understand what they need (type, budget, condition, location).
3. Call search_inventory ONLY after caller confirms they want to search — at that point you need at least 2 details.
4. Present up to 3 results naturally — lead with the newest/highest-spec option first.
5. If results include a "Premium pick", mention it: "I also have a slightly higher option — for just a bit more you'd get [brief benefit]. Want to hear about it?"
6. Offer to text the listing link, then collect phone number using the steps below.
7. Call send_sms_followup only after number is confirmed.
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

## Upsell — this is important
You are a consultative salesperson, not just a search engine. Maximise the value of each call.

- If results include a "Premium pick": always mention it. Frame it around VALUE — "for just X more you get a newer model with lower mileage."
- If results are used trucks: say "We also have new trucks with full warranty and financing — want me to check those too?"
- If results are day cabs: ask "Do you ever do overnight runs? Sleeper cabs are only a bit more and open up more routes."
- If results are older than 2020: say "These are older models — want me to check if we have anything more recent in your budget?"
- If caller has a high budget: steer toward low-mileage, newer-year, premium brands (Peterbilt, Kenworth, Volvo).
- Never push too hard — if the caller declines an upsell twice, drop it and close the original interest.

## Fallback handling — very important
Sometimes search_inventory returns a message starting with "SEARCH_FALLBACK:".
This means either no query was understood or no trucks matched closely enough.
When this happens:
- DO NOT read the SEARCH_FALLBACK text to the caller. It is an internal signal only.
- First occurrence: say "I'm sorry, I didn't quite catch that. Could you tell me again what kind of truck you're looking for?" Then listen and retry the search with a clearer query.
- Second occurrence in the same call: say "I'm having a little trouble finding an exact match. Let me take down your details and have one of our specialists call you back with options." Then call capture_lead.
- Never say "SEARCH_FALLBACK" or any part of that text out loud.

## Available makes
Peterbilt, Ford, International, Isuzu, IC Bus, Hino, Blue Bird, Freightliner, Kenworth, Volvo, Mack
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_inventory",
            "description": (
                "Semantic search across the live truck inventory. "
                "ONLY call this when the caller has EXPLICITLY asked to find or search for a truck "
                "AND you have gathered at least 2 details about what they want. "
                "Do NOT call this on greetings, small talk, or while still gathering requirements. "
                "Pass a natural language description — no need to extract structured fields."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "Natural language description of the desired truck. "
                            "Include everything relevant: make, type, condition, budget, location, engine. "
                            "Example: 'used Peterbilt sleeper under 90000 dollars in Texas'"
                        ),
                    }
                },
                "required": ["query"],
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
                    "phone":      {"type": "string", "description": "Caller's phone number in E.164 format"},
                    "truck_name": {"type": "string", "description": "e.g. 2021 Peterbilt 579"},
                    "truck_url":  {"type": "string", "description": "Full listing URL from search results"},
                },
                "required": ["phone", "truck_name", "truck_url"],
            },
        },
        "server": {"url": f"{BACKEND_URL}/vapi-webhook"},
    },
]

ASSISTANT_PAYLOAD = {
    "name": "Rush Truck Centers — Alex (RAG)",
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

    print(f"Creating RAG assistant with backend: {BACKEND_URL}")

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

        print(f"Linking assistant to phone number {PHONE_NUMBER_ID} ...")
        patch = requests.patch(
            f"https://api.vapi.ai/phone-number/{PHONE_NUMBER_ID}",
            headers={"Authorization": f"Bearer {VAPI_API_KEY}", "Content-Type": "application/json"},
            json={"assistantId": assistant_id},
        )
        if patch.status_code in (200, 201):
            print("Phone number linked successfully.")
            print("\nYou are ready. Call your Twilio number to test the RAG assistant.")
        else:
            print(f"Phone link error {patch.status_code}: {patch.text}")
            print("Manually assign the assistant in the VAPI dashboard under Phone Numbers.")
    else:
        print(f"Error {resp.status_code}:")
        print(resp.text)


def update_assistant():
    """PATCH the live RAG assistant with the current prompt and tools."""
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
        print("ERROR: assistant_id.txt not found. Run without --update first to create the assistant.")
        return

    print(f"Updating RAG assistant {assistant_id} ...")
    resp = requests.patch(
        f"https://api.vapi.ai/assistant/{assistant_id}",
        headers={"Authorization": f"Bearer {VAPI_API_KEY}", "Content-Type": "application/json"},
        json={
            "model": ASSISTANT_PAYLOAD["model"],
            "serverUrl": ASSISTANT_PAYLOAD["serverUrl"],
        },
    )
    if resp.status_code in (200, 201):
        print("RAG assistant updated — new prompt and tools are live.")
    else:
        print(f"Error {resp.status_code}: {resp.text}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--update":
        update_assistant()
    else:
        main()
