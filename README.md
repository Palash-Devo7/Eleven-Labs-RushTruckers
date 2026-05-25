# Rush Truck Centers — Voice AI POC

Voice assistant for Rush Truck Centers inventory. Callers ask about trucks, the AI searches live inventory, upsells, captures leads, and texts listing links.

## Stack
- **Voice pipeline**: VAPI (Deepgram STT + TTS)
- **LLM**: Groq Llama 3.3 70B
- **Backend**: FastAPI + SQLite
- **SMS**: Twilio

---

## Setup (15 minutes)

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
```bash
cp .env.example .env
# Fill in your keys in .env
```

You need:
| Key | Where to get it |
|-----|----------------|
| `VAPI_API_KEY` | dashboard.vapi.ai → Settings → API Keys |
| `GROQ_API_KEY` | console.groq.com → API Keys |
| `TWILIO_ACCOUNT_SID` | console.twilio.com → Account Info |
| `TWILIO_AUTH_TOKEN` | console.twilio.com → Account Info |
| `TWILIO_PHONE_NUMBER` | Your Twilio number in E.164 format e.g. +14155551234 |

### 3. Start ngrok
```bash
ngrok http 8000
```
Copy the `https://xxxx.ngrok-free.app` URL and paste it as `BACKEND_URL` in `.env`.

### 4. Start the backend
```bash
uvicorn main:app --reload --port 8000
```
First startup loads the JSON into SQLite (takes ~2 seconds). Subsequent starts are instant.

Check it's running: http://localhost:8000/health

### 5. Create the VAPI assistant (run once)
```bash
python vapi_setup.py
```
This creates the assistant and saves the ID to `assistant_id.txt`.

### 6. Link to your Twilio number
1. Go to [dashboard.vapi.ai](https://dashboard.vapi.ai) → **Phone Numbers**
2. Import your Twilio number (enter SID + Auth Token)
3. Assign the assistant from step 5 to that number

### 7. Test it
- Call your Twilio number, or
- Use the VAPI dashboard web caller with your assistant ID

---

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Healthcheck |
| POST | `/vapi-webhook` | VAPI tool call handler |
| GET | `/leads` | View captured leads |

---

## How it works

```
Caller → Twilio → VAPI
                    │ Groq Llama 3 extracts intent
                    │ calls tool: search_inventory
                    ↓
              FastAPI /vapi-webhook
                    │ queries SQLite
                    │ returns top 5 trucks + upsell hint
                    ↓
              VAPI reads results aloud
                    │ (optional) calls send_sms_followup
                    │ calls capture_lead
                    ↓
              leads.json updated
              SMS sent via Twilio
```

---

## Scaling path

| Stage | Change |
|-------|--------|
| Go live | Replace SQLite with PostgreSQL |
| 100k+ records | Add indexes, connection pooling |
| High traffic | Add Redis cache for top queries |
| Rich descriptions | Add pgvector for semantic search |

---

## Files

```
main.py          — FastAPI app + VAPI webhook router
database.py      — SQLite init and connection
search.py        — Inventory filter logic + upsell hints
lead.py          — Lead capture to leads.json
sms.py           — Twilio SMS helper
vapi_setup.py    — Creates VAPI assistant via API (run once)
requirements.txt
.env.example
```
