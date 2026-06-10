# Rush Truck Centers Voice AI — Architecture Document (SQL Version)

## What This System Does

This is a voice-powered AI assistant that answers phone calls on behalf of Rush Truck Centers. When a customer dials **+1 762 372 6466**, they are greeted by an AI voice named **Alex**. Alex talks to the customer, understands what kind of truck they want, searches a database of 4,060 trucks in real time, reads out matching results, offers upsell suggestions, sends an SMS with a listing link, and saves the customer's contact details — all without any human involvement.

---

## The Big Picture — How the Pieces Fit Together

```
Customer's Phone
      |
      | (phone call)
      v
  VAPI Platform  <-----> Deepgram (hears the caller / speaks back)
      |                         (Speech-to-Text + Text-to-Speech)
      | (AI brain)
      v
  Groq / LLaMA 3.3 70B
  (decides what to say and what actions to take)
      |
      | (when it needs to search trucks or save a lead)
      | (HTTP request over the internet)
      v
  ngrok Tunnel  (secure bridge from internet → your computer)
      |
      v
  FastAPI Backend  (running on your computer, port 8000)
      |
      |--- search_inventory --> SQLite Database (4,060 trucks)
      |--- capture_lead     --> leads.json file
      |--- send_sms_followup--> Twilio --> Customer's Phone (SMS)
```

Everything in that diagram except the box labelled "FastAPI Backend + SQLite" runs on external cloud servers. The FastAPI backend and the SQLite database live on **your local machine**.

---

## The Seven Components

### 1. VAPI (Voice AI Platform)
**What it is:** A cloud service that manages the entire phone call lifecycle.  
**What it does:**
- Owns the phone number (+1 762 372 6466)
- Receives the incoming call from the customer
- Connects the call to the Deepgram speech engine and the Groq AI brain
- Acts as the traffic controller — it tells the AI what the caller just said and plays the AI's reply back to the caller
- When the AI decides it needs data (e.g., search for trucks), VAPI sends an HTTP request to the backend and waits for the answer

**Analogy:** VAPI is like a conference call operator who patches together the customer, the AI brain, and your computer, and manages who speaks when.

---

### 2. Deepgram (Speech-to-Text and Text-to-Speech)
**What it is:** A cloud service specialized in converting speech to words and words back to speech.  
**What it does:**
- **Listening (Speech-to-Text):** Converts everything the caller says into typed text so the AI brain can read it. Uses the `nova-2` model, tuned for English.
- **Speaking (Text-to-Speech):** Converts the AI's typed reply into a natural-sounding voice and plays it to the caller. Uses the `asteria` voice (a clear, professional female American voice).

**Analogy:** Deepgram is the ears and mouth of the system.

---

### 3. Groq + LLaMA 3.3 70B (The AI Brain)
**What it is:** Groq is a company that runs Meta's open-source LLaMA language model at very high speed (low latency is critical for voice — no one wants to wait 3 seconds for a reply on a phone call).  
**What it does:**
- Reads the conversation history and the system prompt (Alex's personality and rules)
- Decides what to say next
- Decides when to call a tool (e.g., "I should search the inventory now" or "I should save this person's contact details")
- Structures the tool call correctly so VAPI can send it to the backend

**The System Prompt** defines Alex's personality, the conversation flow (greet → understand needs → search → present results → upsell → SMS → capture lead), upsell strategies, and how to handle failures.

---

### 4. ngrok (Secure Internet Tunnel)
**What it is:** A free tool that creates a temporary public internet address that forwards to your laptop.  
**Why it's needed:** Your FastAPI backend runs on your computer. Cloud services like VAPI cannot reach `localhost:8000` directly — that address only exists on your machine. ngrok creates a public HTTPS URL (e.g., `https://thirstily-efractory-corrie.ngrok-free.app`) that VAPI can call, and ngrok forwards that request to your local server.  
**Important limitation:** On the free plan, the ngrok URL changes every time you restart ngrok. When that happens, you must run `vapi_setup.py --update` to tell VAPI the new address.

**Analogy:** ngrok is like a forwarding address — "letters sent to this public address get forwarded to my home."

---

### 5. FastAPI Backend (Your Computer)
**What it is:** A lightweight Python web server that handles requests from VAPI.  
**What it does:**
- Listens on port 8000
- Has three main routes: `/vapi-webhook` (receives tool calls), `/health` (checks the server is alive), `/leads` (view saved leads in a browser)
- When VAPI sends a tool call, the backend figures out which tool was called and runs the right Python function

**File:** `main.py`

---

### 6. SQLite Database (Truck Inventory)
**What it is:** A single-file database (`inventory.db`) stored on your computer. No separate database server needed.  
**What it contains:** 4,060 truck records imported from `rush-truck-centers-inventory.json`. Each record has 23 fields including make, model, year, price, condition, location, engine, body type, mileage, stock number, and a listing URL.  
**How it's queried:** When the AI asks for trucks, the backend translates the AI's parameters (e.g., "Peterbilt, sleeper, under $80,000") into a SQL database query and returns the top 5 matches.

**Files:** `database.py` (creates and populates the DB), `search.py` (queries it)

---

### 7. Twilio (SMS Delivery)
**What it is:** A cloud service for sending SMS messages.  
**What it does:** When Alex offers to text the customer a truck listing link, the backend uses Twilio to send a text message to the customer's phone number containing the listing URL.

**File:** `sms.py`

---

## File Map

| File | Role |
|---|---|
| `main.py` | The web server. Entry point. Routes all VAPI requests to the right function. |
| `database.py` | Creates `inventory.db` from the JSON file on first start. Provides database connections. |
| `search.py` | Translates search parameters into SQL queries. Returns formatted results + upsell hints. |
| `lead.py` | Saves customer contact details to `leads.json`. |
| `sms.py` | Sends a truck listing URL to the customer via Twilio SMS. |
| `vapi_setup.py` | Creates or updates the VAPI assistant in the cloud. Run once after setup or whenever the ngrok URL changes. |
| `start.ps1` | Windows startup script. Runs all setup steps in order so you only have to run one command. |
| `requirements.txt` | List of Python packages the project needs. |
| `.env` | Secret keys and configuration (API keys, ngrok URL). Never share this file. |
| `.env.example` | A safe template showing which keys are needed (no real values). |
| `rush-truck-centers-inventory.json` | The raw truck data file (4,060 trucks, ~3 MB). |
| `inventory.db` | The SQLite database created from the JSON. Auto-generated on first run. |
| `leads.json` | Saved customer leads. Auto-created when the first lead is captured. |
| `assistant_id.txt` | Stores the VAPI assistant ID after creation. Used by `--update` to know which assistant to update. |

---

## Data Flow for a Typical Call

```
Step 1  Customer calls +1 762 372 6466
Step 2  VAPI picks up, plays first message ("I'm Alex...")
Step 3  Deepgram hears the caller's words, converts to text
Step 4  Groq AI reads the text, decides what to say
Step 5  AI decides it has enough info to search → triggers search_inventory tool
Step 6  VAPI sends HTTP POST to ngrok URL /vapi-webhook
Step 7  ngrok forwards to FastAPI on localhost:8000
Step 8  FastAPI calls search_inventory() → queries SQLite → formats results
Step 9  FastAPI returns results text to VAPI
Step 10 Groq AI reads results, crafts a spoken response
Step 11 Deepgram converts text to voice, plays to caller
Step 12 (optional) AI triggers send_sms_followup → Twilio sends SMS
Step 13 (optional) AI triggers capture_lead → saved to leads.json
Step 14 Call ends
```

---

## Environment and Configuration

All sensitive credentials are stored in the `.env` file. This file is never committed to version control.

| Key | What it's for |
|---|---|
| `VAPI_API_KEY` | Authenticates with the VAPI platform to create/update the assistant |
| `GROQ_API_KEY` | Authenticates with Groq to use the LLaMA AI model |
| `TWILIO_ACCOUNT_SID` | Twilio account identifier for SMS |
| `TWILIO_AUTH_TOKEN` | Twilio password for SMS |
| `TWILIO_PHONE_NUMBER` | The Twilio phone number SMS messages are sent from |
| `BACKEND_URL` | The current ngrok public URL — must be updated every time ngrok restarts |

---

## Technology Choices and Why

| Choice | Reason |
|---|---|
| SQL search (not AI vector search) | Truck inventory is purely structured data (numbers and codes). AI vector search is for natural language descriptions, which this data doesn't have. SQL is faster, cheaper, and more predictable here. |
| Groq + LLaMA | Groq's hardware runs LLaMA at ~500 tokens/second. For voice, response latency under 1 second is critical. OpenAI GPT-4 is slower and more expensive. |
| SQLite | Simple, zero-config, single file. No database server to manage. Sufficient for 4,060 records. |
| FastAPI | Fast Python web framework. Minimal code. Automatic API docs at `/docs`. |
| ngrok | Standard tool for exposing local servers for demos and prototypes. Replace with a real cloud server (e.g., Render, Railway, AWS) for production. |

---

## Known Limitations (POC Stage)

- **ngrok URL changes on restart** — must run `vapi_setup.py --update` each time
- **Backend runs on your computer** — if your computer sleeps or shuts down, calls fail
- **No real-time inventory sync** — inventory is a manual JSON dump imported once; a `/reload` endpoint is planned for future updates
- **Free ngrok plan** — limited to 1 tunnel; URL changes every restart
- **No call transfer to a human** — if AI cannot help, it captures a lead for a human to call back

---

## Production Upgrade Path

To move from prototype to production, these changes would be needed:

1. Deploy FastAPI to a cloud server (Render, Railway, or AWS EC2) — removes the ngrok dependency
2. Set up a scheduled job to refresh inventory from the source JSON dump
3. Store leads in a proper database (PostgreSQL) instead of a flat file
4. Add authentication to the `/leads` endpoint
5. Set up monitoring and alerts for server downtime

---

## Alternative Pipeline: ElevenLabs Conversational AI

This project also ships a second voice pipeline that swaps **VAPI + Deepgram** for
**ElevenLabs Conversational AI (Agents Platform)**, which natively owns speech-to-text,
text-to-speech, and call orchestration. The FastAPI backend, SQLite inventory database,
search logic, lead capture, and Twilio SMS are all **shared, unchanged code** — only the
voice orchestration layer and its tool-calling wiring differ.

```
Customer's Phone
      |
      | (phone call, via imported Twilio number)
      v
  ElevenLabs Agent  <-----> ElevenLabs ASR + TTS
      |                     (Speech-to-Text + Text-to-Speech, native)
      | (AI brain via Custom LLM)
      v
  Groq / LLaMA 3.3 70B
  (OpenAI-compatible endpoint, same model as the VAPI pipeline)
      |
      | (when it needs to search trucks or save a lead)
      | (HTTP POST per tool, directly to its configured URL)
      v
  ngrok Tunnel  -->  FastAPI Backend (same as VAPI pipeline)
      |
      |--- /tools/search-inventory   --> SQLite Database (4,060 trucks)
      |--- /tools/capture-lead       --> leads.json
      |--- /tools/send-sms-followup  --> Twilio --> Customer's Phone (SMS)
```

### Key differences from the VAPI pipeline

| Aspect | VAPI pipeline | ElevenLabs pipeline |
|---|---|---|
| Voice orchestration | VAPI | ElevenLabs Conversational AI Agent |
| Speech-to-Text / Text-to-Speech | Deepgram (`nova-2` / `asteria`) | ElevenLabs native ASR + TTS (`eleven_turbo_v2_5`) |
| LLM | Groq Llama 3.3 70B, configured directly in VAPI | Same Groq Llama 3.3 70B, via ElevenLabs **Custom LLM** (OpenAI-compatible endpoint + stored secret) |
| Tool calling | One `/vapi-webhook` endpoint, dispatched by tool name from a `tool-calls` envelope | Three dedicated endpoints (`/tools/search-inventory`, `/tools/capture-lead`, `/tools/send-sms-followup`), each called directly with the tool's arguments as the JSON body |
| Phone number | Linked directly in VAPI | Existing Twilio number imported into ElevenLabs and assigned to the agent |
| Setup script | `vapi_setup.py` | `elevenlabs_setup.py` (`--update` to push prompt/tool/config changes) |

### Files added for this pipeline

| File | Role |
|---|---|
| `elevenlabs_setup.py` | Creates/updates the ElevenLabs agent: system prompt, Custom LLM (Groq), voice, ASR, webhook tools, and Twilio number import + linking. |
| `elevenlabs_agent_id.txt` | Stores the ElevenLabs agent ID after creation. Used by `--update`. |
| `elevenlabs_phone_number_id.txt` | Stores the ElevenLabs phone number ID after the Twilio number is imported. |
| New routes in `main.py`: `/tools/search-inventory`, `/tools/capture-lead`, `/tools/send-sms-followup` | Per-tool webhook endpoints called directly by the ElevenLabs agent. Each wraps the existing `search_inventory`, `save_lead`, and `send_sms` functions and returns `{"result": "<text>"}`. |

### Setup

1. Add `ELEVENLABS_API_KEY` (and optionally `ELEVENLABS_VOICE_ID`) to `.env`.
2. Start the backend and ngrok exactly as for the VAPI pipeline.
3. Run `python elevenlabs_setup.py` once to create the agent and import the Twilio number.
4. Whenever the ngrok URL changes or the prompt/tools are edited, run
   `python elevenlabs_setup.py --update`.
