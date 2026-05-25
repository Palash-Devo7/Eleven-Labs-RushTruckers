import json
import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from database import get_collection
from lead import save_lead
from search import search_inventory
from sms import send_sms

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

app = FastAPI(title="Rush Truck Centers Voice AI — RAG")


@app.on_event("startup")
async def startup():
    get_collection()


@app.get("/health")
async def health():
    col = get_collection()
    return {"status": "ok", "vectors": col.count()}


@app.get("/leads")
async def get_leads():
    if not os.path.exists("leads.json"):
        return {"leads": [], "total": 0}
    with open("leads.json", encoding="utf-8") as f:
        leads = json.load(f)
    return {"leads": leads, "total": len(leads)}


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

            results.append({"toolCallId": tool_id, "result": result})

        return JSONResponse({"results": results})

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
    return f"Unknown tool '{name}'."
