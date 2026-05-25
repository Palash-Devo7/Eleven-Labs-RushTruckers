import logging
import os

from twilio.rest import Client

log = logging.getLogger(__name__)


def send_sms(phone: str, truck_name: str, truck_url: str) -> str:
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    from_number = os.getenv("TWILIO_PHONE_NUMBER")

    if not all([sid, token, from_number]):
        log.error("SMS not configured — missing TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / TWILIO_PHONE_NUMBER")
        return "SMS is not configured yet. I'll make sure a specialist sends those details to you."

    if not phone:
        return "I need your phone number to send the SMS. Could you share it with me?"

    try:
        client = Client(sid, token)
        message = client.messages.create(
            body=f"Hi! Here's the {truck_name} from Rush Truck Centers:\n{truck_url}\n\nQuestions? Call us back anytime.",
            from_=from_number,
            to=phone,
        )
        log.info(f"SMS sent to {phone} — SID: {message.sid}")
        return f"Done! I've sent the listing link to {phone}. You should receive it in a few seconds."
    except Exception as e:
        log.error(f"Twilio SMS failed to {phone}: {e}")
        return f"SMS failed: {e}"
