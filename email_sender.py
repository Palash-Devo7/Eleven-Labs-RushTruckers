import logging
import os
import smtplib
from email.message import EmailMessage

log = logging.getLogger(__name__)


def send_email(email: str, truck_name: str, truck_url: str) -> str:
    gmail_address = os.getenv("GMAIL_ADDRESS")
    gmail_app_password = (os.getenv("GMAIL_APP_PASSWORD") or "").replace(" ", "")

    if not all([gmail_address, gmail_app_password]):
        log.error("Email not configured — missing GMAIL_ADDRESS / GMAIL_APP_PASSWORD")
        return "Email is not configured yet. I'll make sure a specialist sends those details to you."

    if not email:
        return "I need your email address to send that. Could you share it with me?"

    msg = EmailMessage()
    msg["Subject"] = f"Your {truck_name} listing from Rush Truck Centers"
    msg["From"] = gmail_address
    msg["To"] = email
    msg.set_content(
        f"Hi! Here's the {truck_name} from Rush Truck Centers:\n{truck_url}\n\nQuestions? Call us back anytime."
    )

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_address, gmail_app_password)
            server.send_message(msg)
        log.info(f"Email sent to {email}")
        return f"Done! I've sent the listing link to {email}. You should receive it shortly."
    except Exception as e:
        log.error(f"Email send failed to {email}: {e}")
        return f"Email failed: {e}"
