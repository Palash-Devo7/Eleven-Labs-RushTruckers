"""
Run this once to create the ElevenLabs Conversational AI agent for Rush Truck Centers.
Make sure BACKEND_URL in .env points to your live ngrok tunnel first.

Usage:
    python elevenlabs_setup.py            # create agent + import Twilio number
    python elevenlabs_setup.py --update   # push prompt/tool/config changes to existing agent
"""

import os
import sys

from dotenv import load_dotenv
from elevenlabs import ElevenLabs
from elevenlabs.conversational_ai.phone_numbers.types import PhoneNumbersCreateRequestBody_Twilio
from elevenlabs.types import (
    AgentConfig,
    AsrConversationalConfig,
    ConversationalConfig,
    ConvAiSecretLocator,
    CustomLlm,
    LiteralJsonSchemaProperty,
    ObjectJsonSchemaPropertyOutput,
    PromptAgentApiModelOutput,
    PromptAgentApiModelOutputToolsItem_Webhook,
    TtsConversationalConfigOutput,
    WebhookToolApiSchemaConfigOutput,
)

from vapi_setup import SYSTEM_PROMPT

load_dotenv()

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
BACKEND_URL = os.getenv("BACKEND_URL", "").rstrip("/")
GROQ_CUSTOM_LLM_URL = os.getenv("GROQ_CUSTOM_LLM_URL", "https://api.groq.com/openai/v1")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")  # "Rachel"
TOOL_WEBHOOK_SECRET = os.getenv("TOOL_WEBHOOK_SECRET")

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")

AGENT_ID_FILE = "elevenlabs_agent_id.txt"
PHONE_ID_FILE = "elevenlabs_phone_number_id.txt"

RESPONSE_RESULT_SCHEMA = ObjectJsonSchemaPropertyOutput(
    type="object",
    properties={"result": LiteralJsonSchemaProperty(type="string", description="Spoken result text")},
)


def _client() -> ElevenLabs:
    return ElevenLabs(api_key=ELEVENLABS_API_KEY)


def _ensure_secret(client: ElevenLabs, name: str, value: str) -> str:
    """Return the secret_id for a named secret, creating it in ElevenLabs if needed."""
    existing = client.conversational_ai.secrets.list()
    for secret in existing.secrets:
        if secret.name == name:
            return secret.secret_id
    created = client.conversational_ai.secrets.create(name=name, value=value)
    return created.secret_id


def _build_tools(webhook_secret_id: str | None) -> list:
    request_headers = (
        {"X-Webhook-Secret": ConvAiSecretLocator(secret_id=webhook_secret_id)}
        if webhook_secret_id
        else None
    )
    return [
        PromptAgentApiModelOutputToolsItem_Webhook(
            type="webhook",
            name="search_inventory",
            description=(
                "Search the live truck inventory. Call this once you know at least "
                "what type of truck or budget the caller is looking for."
            ),
            api_schema=WebhookToolApiSchemaConfigOutput(
                url=f"{BACKEND_URL}/tools/search-inventory",
                method="POST",
                request_headers=request_headers,
                request_body_schema=ObjectJsonSchemaPropertyOutput(
                    type="object",
                    required=[],
                    properties={
                        "make": LiteralJsonSchemaProperty(type="string", description="Brand e.g. Peterbilt, Ford, International"),
                        "model": LiteralJsonSchemaProperty(type="string", description="Model number e.g. 579, F-650, LT"),
                        "condition": LiteralJsonSchemaProperty(type="string", description="New or Used", enum=["New", "Used"]),
                        "price_min": LiteralJsonSchemaProperty(type="string", description="Minimum price in USD"),
                        "price_max": LiteralJsonSchemaProperty(type="string", description="Maximum price in USD"),
                        "year_min": LiteralJsonSchemaProperty(type="string", description="Earliest model year"),
                        "year_max": LiteralJsonSchemaProperty(type="string", description="Latest model year"),
                        "body_type": LiteralJsonSchemaProperty(type="string", description="e.g. Day Cab, Sleeper, Box Truck"),
                        "unit_type": LiteralJsonSchemaProperty(type="string", description="e.g. Heavy Duty, Medium Duty, Light Duty, Bus"),
                        "location": LiteralJsonSchemaProperty(type="string", description="City or dealership name"),
                        "engine": LiteralJsonSchemaProperty(type="string", description="Engine brand e.g. Cummins, PACCAR, Detroit"),
                    },
                ),
                response_body_schema=RESPONSE_RESULT_SCHEMA,
            ),
        ),
        PromptAgentApiModelOutputToolsItem_Webhook(
            type="webhook",
            name="capture_lead",
            description="Save caller contact info for follow-up. Call before ending the call.",
            api_schema=WebhookToolApiSchemaConfigOutput(
                url=f"{BACKEND_URL}/tools/capture-lead",
                method="POST",
                request_headers=request_headers,
                request_body_schema=ObjectJsonSchemaPropertyOutput(
                    type="object",
                    required=["name", "phone"],
                    properties={
                        "name": LiteralJsonSchemaProperty(type="string", description="Caller full name"),
                        "phone": LiteralJsonSchemaProperty(type="string", description="Caller phone number"),
                        "email": LiteralJsonSchemaProperty(type="string", description="Caller email (optional)"),
                        "interest": LiteralJsonSchemaProperty(type="string", description="Brief summary of what they want"),
                    },
                ),
                response_body_schema=RESPONSE_RESULT_SCHEMA,
            ),
        ),
        PromptAgentApiModelOutputToolsItem_Webhook(
            type="webhook",
            name="send_sms_followup",
            description="Text the caller a link to a specific truck listing. Always ask permission first.",
            api_schema=WebhookToolApiSchemaConfigOutput(
                url=f"{BACKEND_URL}/tools/send-sms-followup",
                method="POST",
                request_headers=request_headers,
                request_body_schema=ObjectJsonSchemaPropertyOutput(
                    type="object",
                    required=["phone", "truck_name", "truck_url"],
                    properties={
                        "phone": LiteralJsonSchemaProperty(type="string", description="Caller's phone number"),
                        "truck_name": LiteralJsonSchemaProperty(type="string", description="e.g. 2021 Peterbilt 579"),
                        "truck_url": LiteralJsonSchemaProperty(type="string", description="Full listing URL from search results"),
                    },
                ),
                response_body_schema=RESPONSE_RESULT_SCHEMA,
            ),
        ),
        PromptAgentApiModelOutputToolsItem_Webhook(
            type="webhook",
            name="send_email_followup",
            description="Email the caller a link to a specific truck listing. Always ask permission first and confirm the email address.",
            api_schema=WebhookToolApiSchemaConfigOutput(
                url=f"{BACKEND_URL}/tools/send-email-followup",
                method="POST",
                request_headers=request_headers,
                request_body_schema=ObjectJsonSchemaPropertyOutput(
                    type="object",
                    required=["email", "truck_name", "truck_url"],
                    properties={
                        "email": LiteralJsonSchemaProperty(type="string", description="Caller's email address"),
                        "truck_name": LiteralJsonSchemaProperty(type="string", description="e.g. 2021 Peterbilt 579"),
                        "truck_url": LiteralJsonSchemaProperty(type="string", description="Full listing URL from search results"),
                    },
                ),
                response_body_schema=RESPONSE_RESULT_SCHEMA,
            ),
        ),
    ]


def _build_conversation_config(groq_secret_id: str, webhook_secret_id: str | None) -> ConversationalConfig:
    return ConversationalConfig(
        agent=AgentConfig(
            first_message=(
                "Thank you for calling Rush Truck Centers. "
                "I'm Alex, your virtual truck specialist. "
                "May I start with your name?"
            ),
            language="en",
            prompt=PromptAgentApiModelOutput(
                prompt=SYSTEM_PROMPT,
                llm="custom-llm",
                custom_llm=CustomLlm(
                    url=GROQ_CUSTOM_LLM_URL,
                    model_id="meta-llama/llama-4-scout-17b-16e-instruct",
                    api_key=ConvAiSecretLocator(secret_id=groq_secret_id),
                ),
                temperature=0.6,
                tools=_build_tools(webhook_secret_id),
            ),
        ),
        tts=TtsConversationalConfigOutput(
            voice_id=ELEVENLABS_VOICE_ID,
            model_id="eleven_turbo_v2",
            speed=0.92,
        ),
        asr=AsrConversationalConfig(
            provider="elevenlabs",
            quality="high",
        ),
    )


def main():
    if not ELEVENLABS_API_KEY:
        print("ERROR: ELEVENLABS_API_KEY not set in .env")
        return
    if not GROQ_API_KEY:
        print("ERROR: GROQ_API_KEY not set in .env")
        return
    if not BACKEND_URL:
        print("ERROR: BACKEND_URL not set in .env — start ngrok first")
        return

    client = _client()

    print("Storing Groq API key as an ElevenLabs secret...")
    groq_secret_id = _ensure_secret(client, "GROQ_API_KEY", GROQ_API_KEY)

    webhook_secret_id = None
    if TOOL_WEBHOOK_SECRET:
        print("Storing tool webhook secret as an ElevenLabs secret...")
        webhook_secret_id = _ensure_secret(client, "TOOL_WEBHOOK_SECRET", TOOL_WEBHOOK_SECRET)
    else:
        print("WARNING: TOOL_WEBHOOK_SECRET not set — tool webhooks will be unauthenticated.")

    print(f"Creating agent with backend: {BACKEND_URL}")
    agent = client.conversational_ai.agents.create(
        name="Rush Truck Centers — Alex (ElevenLabs)",
        conversation_config=_build_conversation_config(groq_secret_id, webhook_secret_id),
    )
    agent_id = agent.agent_id
    print(f"\nAgent created! ID: {agent_id}")

    with open(AGENT_ID_FILE, "w") as f:
        f.write(agent_id)

    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER]):
        print("\nTwilio credentials not fully set in .env — skipping phone number import.")
        print("Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER and re-run to link a number.")
        return

    print(f"\nImporting Twilio number {TWILIO_PHONE_NUMBER} ...")
    phone = client.conversational_ai.phone_numbers.create(
        request=PhoneNumbersCreateRequestBody_Twilio(
            provider="twilio",
            phone_number=TWILIO_PHONE_NUMBER,
            label="Rush Truck Centers",
            sid=TWILIO_ACCOUNT_SID,
            token=TWILIO_AUTH_TOKEN,
        )
    )
    phone_number_id = phone.phone_number_id
    with open(PHONE_ID_FILE, "w") as f:
        f.write(phone_number_id)

    print(f"Linking agent to phone number {phone_number_id} ...")
    client.conversational_ai.phone_numbers.update(phone_number_id, agent_id=agent_id)

    print("\nYou are ready. Call your Twilio number to test the ElevenLabs agent.")


def update_assistant():
    """PATCH the live agent with the current prompt, tools, and voice config (no new agent created)."""
    if not ELEVENLABS_API_KEY:
        print("ERROR: ELEVENLABS_API_KEY not set in .env")
        return
    if not GROQ_API_KEY:
        print("ERROR: GROQ_API_KEY not set in .env")
        return
    if not BACKEND_URL:
        print("ERROR: BACKEND_URL not set in .env — start ngrok first")
        return

    if not os.path.exists(AGENT_ID_FILE):
        print(f"ERROR: {AGENT_ID_FILE} not found — run `python elevenlabs_setup.py` first.")
        return
    with open(AGENT_ID_FILE) as f:
        agent_id = f.read().strip()

    client = _client()
    groq_secret_id = _ensure_secret(client, "GROQ_API_KEY", GROQ_API_KEY)

    webhook_secret_id = None
    if TOOL_WEBHOOK_SECRET:
        webhook_secret_id = _ensure_secret(client, "TOOL_WEBHOOK_SECRET", TOOL_WEBHOOK_SECRET)
    else:
        print("WARNING: TOOL_WEBHOOK_SECRET not set — tool webhooks will be unauthenticated.")

    print(f"Updating agent {agent_id} ...")
    client.conversational_ai.agents.update(
        agent_id,
        conversation_config=_build_conversation_config(groq_secret_id, webhook_secret_id),
    )
    print("Agent updated successfully — new prompt, tools, and config are live.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--update":
        update_assistant()
    else:
        main()
