"""Optional Claude interpreter for the manager voice agent (used only when ANTHROPIC_API_KEY is set).

Claude's single job is to map one utterance to {intent, entities}. It receives the command text and
the list of crops; no farmer, payment or other business records are sent. It cannot read or change
data, cannot confirm actions, and every reply is still built from the database. Any failure
(no key, timeout, bad output) falls back to the offline rules in manager_nlu.py.
"""
import json
import logging
import urllib.request

from ..config import get_settings

log = logging.getLogger("agriflow.claude")
API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2026-10-21"
TIMEOUT_S = 6

INTENTS = {
    "farmer_details": "profile / registration of one farmer", "farmer_submissions": "produce submitted by one farmer",
    "farmer_payment": "payment status of one farmer", "farmers_list": "list or count registered farmers",
    "farmers_pending_info": "farmers with missing information or records awaiting action",
    "collection_summary": "how much crop was collected", "grading_records": "weighment and quality grades",
    "collection_record": "one collection by COL code", "inventory": "available stock",
    "stock_vs_orders": "compare stock with buyer demand, shortages", "match_orders": "match/allocate stock to orders",
    "orders": "buyer orders", "dispatch_status": "status of dispatches", "propose_dispatch": "draft new dispatch proposals",
    "vehicles": "vehicle availability", "payments": "pending payments across farmers", "payment_records": "paid transactions",
    "daily_report": "overall daily report", "report_collection": "generate a collection report",
    "report_inventory": "generate an inventory summary report", "report_payments": "generate a pending payment report",
    "pending_work": "what work is pending", "farmer_requests": "pickup/input/machinery requests, issues, messages",
    "procurement_entry": "record that a farmer delivered produce", "record_weighment": "record weight, moisture, foreign matter",
    "approve_payment": "ORDER to approve payment(s)", "release_payment": "ORDER to release/send payment(s)",
    "approve_dispatch": "ORDER to approve dispatch", "reject_dispatch": "ORDER to reject a dispatch proposal",
    "advance_dispatch": "ORDER to mark a dispatch in transit or delivered", "accept_collection": "ORDER to accept a collection",
    "reject_collection": "ORDER to reject a collection", "navigate": "open a dashboard page", "help": "greeting, help, or none of these",
}
TOOL = {
    "name": "route_command",
    "description": "Report what the FPO manager asked for.",
    "input_schema": {
        "type": "object",
        "required": ["intent"],
        "properties": {
            "intent": {"type": "string", "enum": list(INTENTS)},
            "farmer_name": {"type": "string", "description": "Farmer name exactly as spoken, if any"},
            "crop_code": {"type": "string"},
            "period": {"type": "string", "enum": ["today", "yesterday", "week", "month", "all"]},
            "record_codes": {"type": "array", "items": {"type": "string"}, "description": "e.g. PAY-0030, DSP-0001"},
            "quantity_kg": {"type": "number"},
            "all_items": {"type": "boolean", "description": "true if the order applies to every matching record"},
            "status": {"type": "string", "enum": ["in_transit", "delivered", "paid", "pending"]},
        },
    },
}
SYSTEM = ("You route voice commands from the manager of an Indian farmer producer organisation. Commands are in Hindi, "
          "English or Hinglish and may contain speech recognition errors. Call route_command once. Use only information "
          "present in the command. Choose an ORDER intent only for a clear instruction to change something; questions "
          "about status are read intents. If unsure, use help.\nIntents: "
          + "; ".join(f"{k} = {v}" for k, v in INTENTS.items()))


def enabled() -> bool:
    return bool(get_settings().anthropic_api_key)


def _post(body: dict, key: str) -> dict:
    req = urllib.request.Request(API_URL, data=json.dumps(body).encode(), method="POST",
                                 headers={"x-api-key": key, "anthropic-version": API_VERSION, "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:  # noqa: S310 - fixed https URL
        return json.loads(r.read())


def interpret(text: str, language: str, crop_codes: list[str], previous_intent: str | None) -> dict | None:
    """Returns the tool input ({intent, ...}) or None, in which case the caller uses the offline rules."""
    s = get_settings()
    if not s.anthropic_api_key:
        return None
    model = s.anthropic_model
    forced = model.startswith("claude-haiku")  # larger models reject a forced tool choice
    body = {"model": model, "max_tokens": 600, "system": SYSTEM, "tools": [TOOL],
            "tool_choice": {"type": "tool", "name": TOOL["name"]} if forced else {"type": "auto"},
            "messages": [{"role": "user", "content": json.dumps(
                {"command": text, "ui_language": language, "crop_codes": crop_codes, "previous_intent": previous_intent},
                ensure_ascii=False)}]}
    try:
        out = _post(body, s.anthropic_api_key)
        for block in out.get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == TOOL["name"]:
                data = block.get("input") or {}
                return data if data.get("intent") in INTENTS else None
    except Exception as e:  # noqa: BLE001 - the agent must keep working without the API
        log.warning("Claude interpreter unavailable, using offline rules (%s)", type(e).__name__)
    return None
