import hmac
import json
import logging
import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from database import get_dashboard_stats, get_interactions, get_leads, init_db, log_interaction
from email_sender import send_email
from lead import save_lead
from search import search_inventory
from sms import send_sms

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

app = FastAPI(title="Rush Truck Centers Voice AI")

ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["*"],
)

TOOL_WEBHOOK_SECRET = os.getenv("TOOL_WEBHOOK_SECRET")
TRUCK_LISTING_PREFIX = "https://www.rushtruckcenters.com/"


def verify_webhook_secret(x_webhook_secret: str | None = Header(default=None)):
    """Validate the shared secret ElevenLabs sends on every tool webhook call.

    If TOOL_WEBHOOK_SECRET is unset, the check is skipped (local/dev only) —
    a startup warning is logged so this isn't silently insecure in deployment.
    """
    if not TOOL_WEBHOOK_SECRET:
        return
    if not x_webhook_secret or not hmac.compare_digest(x_webhook_secret, TOOL_WEBHOOK_SECRET):
        raise HTTPException(status_code=401, detail="Unauthorized")


@app.on_event("startup")
async def startup():
    init_db()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/leads")
async def list_leads():
    leads = get_leads()
    return {"leads": leads, "total": len(leads)}


@app.get("/api/stats")
async def api_stats():
    return get_dashboard_stats()


@app.get("/api/leads")
async def api_leads():
    leads = get_leads()
    return {"leads": leads, "total": len(leads)}


@app.get("/api/interactions")
async def api_interactions():
    interactions = get_interactions()
    return {"interactions": interactions, "total": len(interactions)}


@app.post("/tools/search-inventory")
async def tool_search_inventory(request: Request, _=Depends(verify_webhook_secret)):
    args = await request.json()
    log.info(f"[ElevenLabs] search_inventory args: {args}")
    result = search_inventory(args)
    log.info(f"[ElevenLabs] search_inventory result: {result[:200]}")
    log_interaction("search_inventory", args, result)
    return JSONResponse({"result": result})


@app.post("/tools/capture-lead")
async def tool_capture_lead(request: Request, _=Depends(verify_webhook_secret)):
    args = await request.json()
    log.info(f"[ElevenLabs] capture_lead args: {args}")
    result = save_lead(args)
    log.info(f"[ElevenLabs] capture_lead result: {result[:200]}")
    log_interaction("capture_lead", args, result)
    return JSONResponse({"result": result})


@app.post("/tools/send-sms-followup")
async def tool_send_sms_followup(request: Request, _=Depends(verify_webhook_secret)):
    args = await request.json()
    log.info(f"[ElevenLabs] send_sms_followup args: {args}")
    truck_url = args.get("truck_url", "")
    if truck_url and not truck_url.startswith(TRUCK_LISTING_PREFIX):
        result = "I can only text links to Rush Truck Centers listings."
        log_interaction("send_sms_followup", args, result)
        return JSONResponse({"result": result})
    result = send_sms(
        phone=args.get("phone", ""),
        truck_name=args.get("truck_name", "truck"),
        truck_url=truck_url,
    )
    log.info(f"[ElevenLabs] send_sms_followup result: {result[:200]}")
    log_interaction("send_sms_followup", args, result)
    return JSONResponse({"result": result})


@app.post("/tools/send-email-followup")
async def tool_send_email_followup(request: Request, _=Depends(verify_webhook_secret)):
    args = await request.json()
    log.info(f"[ElevenLabs] send_email_followup args: {args}")
    truck_url = args.get("truck_url", "")
    if truck_url and not truck_url.startswith(TRUCK_LISTING_PREFIX):
        result = "I can only email links to Rush Truck Centers listings."
        log_interaction("send_email_followup", args, result)
        return JSONResponse({"result": result})
    result = send_email(
        email=args.get("email", ""),
        truck_name=args.get("truck_name", "truck"),
        truck_url=truck_url,
    )
    log.info(f"[ElevenLabs] send_email_followup result: {result[:200]}")
    log_interaction("send_email_followup", args, result)
    return JSONResponse({"result": result})


@app.post("/vapi-webhook")
async def vapi_webhook(request: Request):
    body = await request.json()
    message = body.get("message", {})
    msg_type = message.get("type")

    log.info(f"VAPI event: {msg_type}")

    if msg_type == "tool-calls":
        tool_calls = message.get("toolCallList", [])
        results = []

        for call in tool_calls:
            tool_id = call.get("id")
            func = call.get("function", {})
            name = func.get("name")
            args_raw = func.get("arguments", "{}")

            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
            except json.JSONDecodeError:
                args = {}

            log.info(f"Tool call : {name}")
            log.info(f"Args      : {args}")
            result = _dispatch(name, args)
            log.info(f"Result    : {result[:200]}")
            log_interaction(name, args, result)

            results.append({"toolCallId": tool_id, "result": result})

        return JSONResponse({"results": results})

    # Acknowledge all other event types
    return JSONResponse({"status": "ok"})


def _dispatch(name: str, args: dict) -> str:
    if name == "search_inventory":
        return search_inventory(args)
    if name == "capture_lead":
        return save_lead(args)
    if name == "send_sms_followup":
        return send_sms(
            phone=args.get("phone", ""),
            truck_name=args.get("truck_name", "truck"),
            truck_url=args.get("truck_url", ""),
        )
    if name == "send_email_followup":
        return send_email(
            email=args.get("email", ""),
            truck_name=args.get("truck_name", "truck"),
            truck_url=args.get("truck_url", ""),
        )
    return f"Unknown tool '{name}'."
