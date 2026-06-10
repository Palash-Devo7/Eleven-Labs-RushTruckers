# Rush Truck Centers Voice AI — How It Works (SQL Version)
### A Complete Guide for Non-Technical Readers

---

## Before We Start: What This System Is

Imagine a very knowledgeable call center agent named **Alex** who:
- Never sleeps, never takes breaks
- Has the complete Rush Truck Centers inventory of 4,060 trucks memorized
- Speaks naturally with customers on the phone
- Can search trucks instantly, offer smart upgrade suggestions, text listing links to customers, and save their contact details

This document explains exactly how Alex works — from pressing the power button to the end of a customer call — in plain English.

---

## Part 1: Starting the System

### How to Start

Open a PowerShell window, navigate to the project folder, and run:

```
.\start.ps1
```

The startup script (`start.ps1`) does four things automatically, in order:

---

### Step 1 of 4: Install Dependencies

```
pip install -r requirements.txt --quiet
```

**What happens:** Python downloads and installs the libraries this project needs. Think of these as the tools in Alex's toolbox — without them, the server cannot run.

**Libraries installed:**
- `fastapi` — the web server framework
- `uvicorn` — the engine that runs FastAPI
- `python-dotenv` — reads the `.env` secrets file
- `twilio` — sends SMS messages
- `requests` — makes HTTP calls to the VAPI cloud service

---

### Step 2 of 4: Start ngrok

```
Start-Process powershell -ArgumentList "-NoExit", "-Command", "ngrok http 8000"
```

**What happens:** A new window opens running `ngrok`. ngrok creates a public internet address (like `https://thirstily-xyz.ngrok-free.app`) that points to your computer.

**Why this is needed:** Your server runs on your own computer at address `localhost:8000`. The VAPI cloud platform (which lives on servers in the internet) cannot reach `localhost` — that address only exists on your machine. ngrok creates a public doorbell on the internet that forwards incoming knocks to your local server.

**What you do:** Look at the ngrok window, copy the `https://...` URL, and paste it back into the startup script and in .env file.


---

### Step 3 of 4: Start the FastAPI Server

```
python -m uvicorn main:app --reload --port 8000
```

**What happens:** A second new window opens running the Python web server. This is the "brain" on your computer that:
- Listens for requests from VAPI
- Searches the truck database
- Saves leads
- Sends SMS messages

The server is ready when you see `Application startup complete` in that window.

**The `--reload` flag** means the server automatically restarts if you edit any Python file — useful during development.

**Also during this step:** On the very first run, the server checks if `inventory.db` exists. If not, it reads the 4,060 truck records from `rush-truck-centers-inventory.json` and loads them into the database. This takes about 10–20 seconds the first time. Every subsequent start skips this and is instant.

---

### Step 4 of 4: Update VAPI Assistant

```
python vapi_setup.py --update
```

**What happens:** The script connects to the VAPI cloud service and tells it "the backend server is now reachable at this new ngrok URL." From this point forward, when a customer calls, VAPI knows where to send tool requests.

**Why this is needed every time:** The free ngrok plan generates a different random URL each time you start ngrok. VAPI needs to know the current URL. If you skip this step, tool calls (truck searches, lead capture, SMS) will fail because VAPI is still trying to reach the old URL.

---

### When Startup is Complete

The script prints:

```
========================================
  ALL SYSTEMS GO
========================================

  Backend : http://localhost:8000
  Health  : https://your-ngrok-url/health
  Leads   : https://your-ngrok-url/leads
  Phone   : +1 762 372 6466
```

The system is now live. You can call **+1 762 372 6466** to talk to Alex.

---

## Part 2: What Happens When a Customer Calls

Let's trace a full call step by step. The customer's name is Maria, and she wants a used Peterbilt sleeper cab under $60,000.

---

### Phase 1: The Call is Answered

1. Maria dials **+1 762 372 6466**
2. This is a Twilio phone number that is registered inside VAPI
3. VAPI picks up the call immediately (no ringing, no hold music)
4. VAPI plays the first message: *"Thank you for calling Rush Truck Centers. I'm Alex, your virtual truck specialist. May I start with your name?"*
5. This message is converted to speech by **Deepgram** using the `asteria` voice

---

### Phase 2: Listening to Maria

6. Maria says: *"Hi, I'm Maria"*
7. **Deepgram** (the ears) listens to her audio and converts it to typed text: `"Hi, I'm Maria"`
8. This text is sent to **Groq** (the AI brain, running LLaMA 3.3 70B)
9. Groq reads the full conversation history and Alex's instruction rules, and decides: *"I now have the caller's name. I should ask what kind of truck they want."*
10. Groq produces a reply: *"Nice to meet you, Maria! What kind of truck are you looking for today?"*
11. Deepgram converts this to speech and plays it to Maria

---

### Phase 3: Gathering Requirements

The conversation continues. Maria says she wants a used Peterbilt sleeper cab, and her budget is under $60,000.

At this point, the AI has **at least 2 criteria** (which is the rule for triggering a search):
- Make = Peterbilt
- Condition = Used
- Body type = Sleeper
- Price max = $60,000

Now Groq decides: *"I have enough information. I should search the inventory."*

---

### Phase 4: The Inventory Search (The Most Technical Part)

This is where your computer's backend becomes involved.

**Step A — Groq triggers a tool call**

Groq tells VAPI: "I need to call the `search_inventory` tool with these parameters:"
```
{
  "make": "Peterbilt",
  "condition": "Used",
  "body_type": "Sleeper",
  "price_max": 60000
}
```

**Step B — VAPI sends an HTTP request to your computer**

VAPI sends a POST request to your ngrok URL: `https://your-ngrok-url.ngrok-free.app/vapi-webhook`

The request looks like this:
```json
{
  "message": {
    "type": "tool-calls",
    "toolCallList": [
      {
        "id": "call_abc123",
        "function": {
          "name": "search_inventory",
          "arguments": "{\"make\":\"Peterbilt\",\"condition\":\"Used\",\"body_type\":\"Sleeper\",\"price_max\":60000}"
        }
      }
    ]
  }
}
```

**Step C — ngrok forwards this to your local server**

ngrok is running in its window. It receives VAPI's request and forwards it to `http://localhost:8000/vapi-webhook` on your machine.

**Step D — `main.py` receives the request**

The `vapi_webhook()` function in `main.py` handles this:
1. It reads the body of the request
2. It sees `type = "tool-calls"` — meaning the AI wants to run a tool
3. It loops through the list of tool calls (usually just one)
4. For each call, it reads the `name` field (`"search_inventory"`) and the `arguments`
5. It calls `_dispatch("search_inventory", args)` — which is a simple router function
6. `_dispatch` sees the name is `"search_inventory"` and calls `search_inventory(args)` from `search.py`

**Step E — `search.py` fuzzy-normalizes the inputs**

Before searching, the code cleans up the inputs to handle voice recognition mistakes:

- If the AI heard the customer say "Pete" or "Peterbuilt" (a common mispronunciation), the `_normalize_make()` function maps these to the correct spelling "Peterbilt"
- If the customer said "18 wheeler" or "semi", `_normalize_body()` maps this to "sleeper" which is the term used in the database
- This ensures that even imperfect speech recognition doesn't break the search

**Step F — `search.py` builds and runs a SQL query**

The function translates the parameters into a database query. In plain English, the query says:

*"Find all trucks where: make contains 'peterbilt' AND condition is 'used' AND body_type contains 'sleeper' AND price is 60000 or less. Sort by newest year first, then cheapest first. Give me the top 5 results."*

The database (`inventory.db`) runs this query against 4,060 records in milliseconds and returns matching trucks.

**Step G — Results are formatted**

If trucks are found, the function builds a human-readable response:

```
I found 12 trucks matching your criteria. Here are the top 5:

1. 2022 Peterbilt 389 — $58,500, Used, PACCAR MX-13, 10-Speed Automatic, 287,000 miles. 
   At Houston, TX. Stock #TX4821. Listing: https://...

2. 2021 Peterbilt 579 — $55,000, Used, PACCAR MX-13, Automated, 310,000 miles. 
   At Dallas, TX. Stock #TX3197. Listing: https://...

[... up to 5 results ...]

Premium pick — for just 4,500 dollars more: 2023 Peterbilt 389 at $64,500, 
180,000 miles, Used, PACCAR MX-13. Stock #TX9922. Would you like to hear 
more about this one?
```

Notice the **"Premium pick"** at the end. The code automatically looks for a truck priced up to 25% above the customer's budget. If it finds one, it adds this upsell suggestion.

**Step H — The response goes back to VAPI**

`main.py` wraps the formatted text in a JSON response and sends it back to VAPI:
```json
{
  "results": [
    {
      "toolCallId": "call_abc123",
      "result": "I found 12 trucks matching your criteria. Here are the top 5: ..."
    }
  ]
}
```

**Step I — Groq reads the results and speaks to Maria**

Groq receives the search results as text. It now crafts a spoken response following Alex's rules:
- Never read more than 3 results (even though 5 were returned — 5 are returned so Groq can pick the best 3)
- Lead with the newest/highest-spec option
- Mention the Premium pick naturally
- Keep each response 2-3 sentences

Example spoken response: *"Great news Maria — I found 12 used Peterbilt sleepers in your budget! The top option is a 2022 Peterbilt 389 at fifty eight thousand five hundred dollars with two eighty seven thousand miles in Houston. I also have a 2023 model for just four thousand five hundred dollars more — newer year, lower mileage. Want me to tell you more about either of these?"*

Deepgram converts this to speech and plays it to Maria.

---

### Phase 5: Upsell Logic

The `_build_upsell()` function in `search.py` runs four automatic checks after every search:

**Check 1 — Budget Stretch**
If the customer gave a maximum price, the code searches for one truck priced between the customer's max and 25% above it. If found, it appends a "Premium pick" line. Alex is instructed to always mention this naturally.

**Check 2 — Condition Upgrade**
If the customer searched for "Used" trucks, the code adds: *"These are our used options. We also have new trucks available — would you like me to check new inventory for a similar spec?"*

**Check 3 — Body Type Upgrade**
If the customer searched for a "Day Cab", the code adds: *"If you ever do long-haul routes, I can also pull up sleeper cab options."*

**Check 4 — Year Upgrade**
If the top results returned are all older than 2020, the code adds a nudge to check newer models.

---

### Phase 6: Sending an SMS

After presenting results, Alex asks: *"Would you like me to text you the listing link? Please share your phone number with the country code — for example, plus 1 for US."*

Maria says: *"Sure, it's plus 1 seven one two five five five one two three four."*

Groq triggers the `send_sms_followup` tool with:
```json
{
  "phone": "+17125551234",
  "truck_name": "2022 Peterbilt 389",
  "truck_url": "https://rush-truck-centers.com/listing/TX4821"
}
```

VAPI sends this to your backend. `main.py` routes it to `sms.py`.

The `send_sms()` function in `sms.py`:
1. Reads the Twilio credentials from the `.env` file
2. Uses the Twilio library to send an SMS to Maria's phone
3. The SMS says: *"Hi! Here's the 2022 Peterbilt 389 from Rush Truck Centers: [URL]. Questions? Call us back anytime."*
4. Returns a success message that Alex reads aloud: *"Done! I've sent the listing link to that number. You should receive it in a few seconds."*

---

### Phase 7: Capturing the Lead

Before ending the call, Alex asks for contact details. Groq triggers `capture_lead` with:
```json
{
  "name": "Maria",
  "phone": "+17125551234",
  "email": "",
  "interest": "Used Peterbilt sleeper cab under $60,000, Houston area"
}
```

The `save_lead()` function in `lead.py`:
1. Creates a lead object with name, phone, email, interest, and a timestamp
2. Opens `leads.json` (or creates it if it doesn't exist)
3. Adds the new lead to the list
4. Saves the file
5. Returns a confirmation: *"Perfect, I've noted your details, Maria. A Rush Truck Centers specialist will follow up with you shortly."*

---

### Phase 8: Call Ends

Alex says goodbye: *"Thank you for calling Rush Truck Centers. Have a great day!"*

The call is over. The lead is saved in `leads.json` and can be viewed by opening `https://your-ngrok-url/leads` in a browser.

---

## Part 3: File-by-File Function Reference

### `main.py` — The Web Server

This is the entry point of the whole backend system. Every request from VAPI arrives here first.

**`startup()` function**
- Runs automatically when the server starts
- Calls `init_db()` to make sure the database is ready
- This is where the 4,060 trucks get loaded on the very first run

**`health()` function**
- Accessible at `/health`
- Returns `{"status": "ok"}`
- Used to quickly verify the server is running (you can open it in a browser)

**`get_leads()` function**
- Accessible at `/leads`
- Opens `leads.json` and returns all saved leads
- Open `https://your-ngrok-url/leads` in a browser to see the list in a readable format

**`vapi_webhook()` function** *(the most important function)*
- Accessible at `/vapi-webhook` via POST
- Receives every event VAPI sends (call started, tool-call requested, call ended, etc.)
- Looks at the `type` field to decide what to do
- If `type == "tool-calls"`: loop through each tool call and process it
- All other event types: just reply `{"status": "ok"}` to acknowledge receipt
- For tool calls, extracts the tool name and arguments, then calls `_dispatch()`

**`_dispatch()` function**
- A simple router that reads the tool name and calls the right function
- `"search_inventory"` → calls `search_inventory()` from `search.py`
- `"capture_lead"` → calls `save_lead()` from `lead.py`
- `"send_sms_followup"` → calls `send_sms()` from `sms.py`
- Unknown name → returns an error message (safe fallback)

---

### `database.py` — Inventory Database Setup

**`get_conn()` function**
- Opens a connection to `inventory.db`
- Sets `row_factory = sqlite3.Row` so query results can be read by column name (e.g., `row["price"]`) rather than by position number
- Called by `search.py` every time a search is performed

**`init_db()` function**
- Called once on server startup
- Checks if `inventory.db` already exists. If yes, prints its size and returns immediately (no work to do)
- If not, it:
  1. Opens `rush-truck-centers-inventory.json` and reads all 4,060 records
  2. Creates the `inventory` table with 23 columns (uid, stock_number, vin, name, condition, make, model, year, price, engine, etc.)
  3. Creates database indexes on the most-searched columns (make, model, condition, price, year, body_type, location) — indexes make queries dramatically faster, like an index in a book
  4. Inserts all 4,060 records into the table in one batch operation
  5. Saves (commits) the database

---

### `search.py` — Inventory Search Engine

This is the most complex file. It translates what the AI heard from the customer into a database query.

**The `KNOWN_MAKES` list and `_MAKE_ALIASES` dictionary**
- `KNOWN_MAKES` = the official list of truck brands in the inventory: Peterbilt, Ford, International, Isuzu, IC Bus, Hino, Blue Bird, Freightliner, Kenworth, Volvo, Mack
- `_MAKE_ALIASES` = a lookup table for common voice recognition errors and abbreviations. For example: `"pete"` → `"Peterbilt"`, `"peterbuilt"` → `"Peterbilt"`, `"intl"` → `"International"`

**The `_BODY_ALIASES` dictionary**
- Translates common spoken body type names to the exact terms used in the database
- `"18 wheeler"` → `"sleeper"`, `"semi"` → `"sleeper"`, `"box van"` → `"box"`, `"flat bed"` → `"flatbed"`

**`_normalize_make()` function**
- Takes whatever make name the AI extracted from the conversation
- First checks the aliases dictionary for an exact match
- If not found, uses fuzzy matching (a technique that finds the closest word even with typos) to pick the most likely correct spelling from `KNOWN_MAKES`
- Returns the correctly spelled make name

**`_normalize_body()` function**
- Simpler — just looks up the body type in `_BODY_ALIASES` and returns the canonical version
- If not in the dictionary, returns the original value unchanged

**`FALLBACK_NO_PARAMS` and `FALLBACK_NO_RESULTS` constants**
- Special text strings that start with `"SEARCH_FALLBACK:"`
- Alex's system prompt is trained to recognize these as internal signals (not to read them aloud)
- `FALLBACK_NO_PARAMS`: returned when the AI didn't extract any usable filters from the conversation (e.g., caller only said "I want a truck" with no other details)
- `FALLBACK_NO_RESULTS`: returned when the filters are valid but no trucks in the database match them

**`search_inventory()` function** *(the core search)*
1. Makes a copy of the parameters to avoid modifying the original
2. Normalizes make and body_type using the functions above
3. Checks if at least one search filter was provided — if none, returns `FALLBACK_NO_PARAMS`
4. Opens a database connection
5. Dynamically builds a SQL WHERE clause based on which parameters were provided:
   - Make and model use `LIKE` (partial match — searching for "Peterbilt" matches "Peterbilt 389")
   - Condition uses exact match (must be exactly "new" or "used")
   - Price uses `<=` (less than or equal) and `>=` (greater than or equal)
   - Year uses `>=` and `<=`
   - Body type, unit type, location, engine use `LIKE` (partial match)
6. Runs two queries: one to count total matches, one to get the top 5 results ordered by newest year then lowest price
7. If no rows returned, returns `FALLBACK_NO_RESULTS`
8. Formats the results into a readable text block with name, price, condition, engine, transmission, mileage, location, stock number, and URL for each truck
9. Calls `_build_upsell()` and appends its output to the response
10. Returns the complete text to `main.py`

**`_build_upsell()` function**
- Takes the search parameters and the result rows
- Runs up to 4 upsell checks and appends appropriate text for each that triggers:
  1. **Budget stretch**: searches DB for one truck priced 1x–1.25x the customer's maximum price. If found, appends "Premium pick" text with the price difference.
  2. **Condition upgrade**: if customer searched "used", appends mention of new inventory option.
  3. **Body type upgrade**: if customer searched "day cab", appends sleeper mention.
  4. **Year upgrade**: if the highest year in the top results is older than 2020, appends a suggestion to check newer models.

---

### `lead.py` — Lead Capture

**`save_lead()` function**
1. Extracts name, phone, email, and interest from the parameters
2. Adds a timestamp (current date and time in ISO format, e.g., `2025-05-25T14:32:10`)
3. Reads the existing `leads.json` file if it exists (or starts with an empty list)
4. Appends the new lead to the list
5. Writes the updated list back to `leads.json`
6. Returns a friendly confirmation message that Alex reads to the customer

**The `leads.json` file** grows over time, one entry per call where a lead was captured. It looks like:
```json
[
  {
    "name": "Maria",
    "phone": "+17125551234",
    "email": "",
    "interest": "Used Peterbilt sleeper under $60,000, Houston area",
    "timestamp": "2025-05-25T14:32:10"
  }
]
```

---

### `sms.py` — SMS Sending

**`send_sms()` function**
1. Reads `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_PHONE_NUMBER` from environment variables (the `.env` file)
2. If any of these are missing, returns a graceful fallback message (doesn't crash)
3. If the caller's phone number is missing, asks Alex to request it from the caller
4. Creates a Twilio client using the credentials
5. Calls `client.messages.create()` with:
   - `body`: the SMS text ("Hi! Here's the [truck name] from Rush Truck Centers: [URL]...")
   - `from_`: the Twilio phone number
   - `to`: the caller's phone number
6. If Twilio succeeds: returns a success message
7. If anything fails (invalid number, Twilio error, etc.): catches the exception and returns a polite failure message — Alex tells the customer to note the stock number and a specialist will follow up

---

### `vapi_setup.py` — VAPI Assistant Configuration

This file defines everything about Alex — personality, voice, tools, and rules — and sends it to the VAPI cloud.

**`SYSTEM_PROMPT` constant**
- A large block of text that defines Alex's behavior
- Written in a style that AI models understand as instructions
- Covers: how to greet callers, the conversation flow, when to search, how to present results, upsell strategies, SMS rules, and how to handle fallbacks
- This is what makes Alex a "consultative salesperson" rather than just a search engine

**`TOOLS` list**
- Defines the three tools VAPI/Groq can call:
  1. `search_inventory` — with all search parameters (make, model, condition, prices, years, body type, etc.)
  2. `capture_lead` — with name, phone, email, interest
  3. `send_sms_followup` — with phone, truck_name, truck_url
- Each tool has a `"server": {"url": "..."}` pointing to your ngrok backend URL

**`ASSISTANT_PAYLOAD` dictionary**
- The complete configuration sent to VAPI's API when creating the assistant:
  - `model`: Use Groq with LLaMA 3.3 70B, temperature 0.6 (slightly creative but mostly consistent)
  - `voice`: Use Deepgram's `asteria` voice
  - `transcriber`: Use Deepgram's `nova-2` model, English US
  - `firstMessage`: What Alex says the moment a call connects
  - `endCallMessage`: What Alex says when hanging up
  - `silenceTimeoutSeconds: 30`: If no speech for 30 seconds, end the call
  - `maxDurationSeconds: 600`: Maximum call length is 10 minutes

**`main()` function**
- Used the first time to create a brand-new VAPI assistant
- Sends a POST request to `https://api.vapi.ai/assistant` with the full configuration
- On success, saves the assistant ID to `assistant_id.txt`
- Then links the assistant to the Twilio phone number using a PATCH request

**`update_assistant()` function**
- Used on every subsequent start (via `python vapi_setup.py --update`)
- Reads the assistant ID from `assistant_id.txt` (or uses the hardcoded fallback ID)
- Sends a PATCH request to update only the model configuration and server URL
- Does not create a new assistant — just updates the existing one with the new ngrok URL

---

### `start.ps1` — Startup Script

A Windows PowerShell script that automates the full startup sequence so you don't have to run 4 commands manually.

**What it does step by step:**
1. Sets the working directory to the project folder
2. Installs Python dependencies with pip
3. Opens a new PowerShell window running ngrok
4. Prompts you to paste the ngrok URL
5. Updates the `BACKEND_URL` line in the `.env` file with the new URL (using find-and-replace on the file)
6. Opens another new PowerShell window running the FastAPI server
7. Waits 4 seconds for the server to initialize
8. Runs `python vapi_setup.py --update` to tell VAPI the new URL
9. Prints a summary of all active URLs and the phone number

---

## Part 4: What Happens When Things Go Wrong

### Scenario 1: Caller Says Something Vague ("I want a truck")

The AI tries to call `search_inventory` but has no meaningful filters. `search.py` detects this (no recognized filter fields have values) and returns `FALLBACK_NO_PARAMS`.

Alex's instructions say: when you see `SEARCH_FALLBACK`, do NOT read it aloud. Instead, say: *"I'm sorry, I didn't quite catch that. Could you tell me again what kind of truck you're looking for?"*

If this happens a second time in the same call, Alex captures a lead and promises a human specialist will call back.

### Scenario 2: No Trucks Match the Filters

`search.py` runs the SQL query and gets zero results. It returns `FALLBACK_NO_RESULTS`.

Alex is instructed to say: *"I didn't find an exact match for that. Can we adjust your budget, location, or condition to broaden the search?"*

### Scenario 3: ngrok Restarts (URL Changes)

If you restart ngrok, VAPI still has the old URL. Calls will still connect, but any tool call (search, lead, SMS) will fail because VAPI sends requests to the old (dead) URL.

Fix: run `python vapi_setup.py --update` with the new ngrok URL in `.env`.

### Scenario 4: Server is Not Running

If the FastAPI server crashes or the computer sleeps, VAPI cannot reach the backend. Tool calls will time out. Alex may say something like "I'm having trouble accessing the inventory right now."

Fix: restart the server with `.\start.ps1`.

### Scenario 5: Twilio SMS Fails

If the phone number format is wrong (e.g., missing country code), Twilio rejects it. `sms.py` catches the exception and returns a polite message. Alex tells the customer to note the stock number and that a specialist will follow up.

---

## Part 5: Viewing Leads

Every captured lead is saved in `leads.json` in the project folder.

**Option 1: Open in a browser**
While the server is running, visit: `https://your-ngrok-url/leads`

You'll see a JSON response like:
```json
{
  "leads": [
    {
      "name": "Maria",
      "phone": "+17125551234",
      "email": "",
      "interest": "Used Peterbilt sleeper under $60,000, Houston area",
      "timestamp": "2025-05-25T14:32:10"
    }
  ],
  "total": 1
}
```

**Option 2: Open the file directly**
Open `leads.json` with any text editor or Notepad.

---

## Part 6: The Complete Call Flow — Summary

```
Customer calls +1 762 372 6466
        ↓
VAPI answers, Deepgram plays first message
        ↓
Customer speaks → Deepgram transcribes to text → Groq reads it
        ↓
Groq decides what to say, following Alex's rules
        ↓
[ If Groq needs to search inventory ]
        ↓
Groq triggers "search_inventory" tool call
VAPI sends POST request to ngrok URL
ngrok forwards to FastAPI on localhost:8000
main.py receives request, calls _dispatch()
_dispatch calls search_inventory() in search.py
search.py normalizes inputs, builds SQL query
SQLite queries inventory.db, returns matches
search.py formats results + upsell suggestions
Response sent back to VAPI
Groq crafts spoken response from results
Deepgram converts to voice, plays to customer
        ↓
[ If customer wants SMS ]
        ↓
Groq triggers "send_sms_followup"
sms.py uses Twilio to send text message to customer
        ↓
[ Before hanging up ]
        ↓
Groq triggers "capture_lead"
lead.py saves contact details to leads.json
        ↓
Alex says goodbye, call ends
```

---

## Quick Reference: Key Information

| Item | Value |
|---|---|
| Phone Number | +1 762 372 6466 |
| VAPI Assistant ID | a4867f40-c9a6-4025-9b86-9b89fd33e74e |
| Inventory Size | 4,060 trucks |
| Database File | inventory.db (auto-created) |
| Leads File | leads.json (auto-created) |
| Server Port | 8000 |
| Start Command | `.\start.ps1` |
| Update VAPI only | `python vapi_setup.py --update` |
| View Leads | `https://your-ngrok-url/leads` |
| Health Check | `https://your-ngrok-url/health` |
| Max Call Length | 10 minutes |
| AI Voice Name | Alex (Deepgram Asteria voice) |
| AI Model | LLaMA 3.3 70B via Groq |
